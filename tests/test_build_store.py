"""The writer: the statements it emits, and the store it leaves behind.

Two layers, split exactly where the binary is. The pure tests pin the shapes
that can corrupt a store silently — which label and identity a statement keys
on, what an edge does when its endpoint is missing, how text is quoted — and
they run on the machine with no `relate` binary, which is what CI is
(`AGENTS.md` "Tests"). The integration tests run a real build from the committed
traces, corpus and policies into `tmp_path`, and skip when the binary is absent.

The build is also the place where a silently skipped `MATCH` becomes a failure,
so the guard is pinned by a test that plants exactly that: an edge whose target
node is never written.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autopsy.build import (
    DDL,
    BuildError,
    build_store,
    manifest,
    manifest_path,
    statements,
    write,
)
from autopsy.corpus import chunk_index, load_corpus
from autopsy.embed import embed_chunks
from autopsy.graph import IDENTITIES, Edge, Graph, Node, build_graph
from autopsy.policies import load_policies, verify_against_corpus
from autopsy.store import RelateNotFound, counts, info, locate_binary
from autopsy.traces import load_traces

ROOT = Path(__file__).resolve().parents[1]
TRACES_DIR = ROOT / "traces"
CORPUS_DIR = ROOT / "corpus"
POLICIES_PATH = ROOT / "policies" / "policies.json"


def _graph() -> Graph:
    """One session that read one chunk: the smallest graph with a real edge."""
    return Graph(
        nodes=(
            Node(
                "Session",
                "s1",
                {"session_id": "s1", "title": "Refund approvals", "step_count": 7},
            ),
            Node(
                "Chunk",
                "doc-a#0",
                {"chunk_id": "doc-a#0", "doc_id": "doc-a", "ordinal": 0},
            ),
        ),
        edges=(Edge("READ", ("Session", "s1"), ("Chunk", "doc-a#0"), {"ordinal": 0}),),
    )


def _rendered(graph: Graph) -> tuple[str, ...]:
    """Everything after the DDL, so a test reads only the statements it pinned."""
    return statements(graph)[len(DDL) :]


# -- the DDL ---------------------------------------------------------------


def test_the_ddl_is_the_twelve_verified_statements() -> None:
    assert len(DDL) == 12
    assert sum(statement.startswith("CREATE CONSTRAINT") for statement in DDL) == 10
    assert sum(statement.startswith("CREATE INDEX") for statement in DDL) == 1
    assert sum(statement.startswith("CREATE VECTOR INDEX") for statement in DDL) == 1
    assert all("IF NOT EXISTS" in statement for statement in DDL)
    # A DDL statement without its guard would fail on the second build.
    assert all(statement.isascii() for statement in DDL)

    vector_index = next(statement for statement in DDL if "VECTOR INDEX" in statement)
    assert "ON (c.embedding)" in vector_index
    assert "WITH [c.doc_id]" in vector_index
    assert "`vector.dimensions`: 128" in vector_index
    assert "`vector.similarity_function`: 'cosine'" in vector_index


def test_every_identity_key_has_exactly_one_uniqueness_constraint() -> None:
    for label, identity in IDENTITIES.items():
        matching = [
            statement
            for statement in DDL
            if f":{label})" in statement and "CONSTRAINT" in statement
        ]
        assert len(matching) == 1, label
        assert f".{identity}" in matching[0]
        assert "IS UNIQUE" in matching[0]
    assert len(IDENTITIES) == 10


# -- node statements -------------------------------------------------------


def test_statements_are_the_ddl_then_one_per_node_then_one_per_edge() -> None:
    graph = _graph()
    rendered = statements(graph)
    assert rendered[: len(DDL)] == DDL
    assert len(rendered) == len(DDL) + len(graph.nodes) + len(graph.edges)
    assert rendered[len(DDL)].startswith("MERGE (n:Session")
    assert rendered[len(DDL) + 1].startswith("MERGE (n:Chunk")
    assert rendered[-1].startswith('MATCH (a:Session {session_id: "s1"})')


def test_a_node_is_keyed_by_its_identity_and_sets_the_rest_on_create() -> None:
    node = Node(
        "Effect",
        "e1",
        {
            "effect_id": "e1",
            "kind": "refund",
            "amount": 1200,
            "irreversible": False,
            "embedding": [0.5, 0.25],
        },
    )
    [statement] = _rendered(Graph((node,), ()))
    assert statement.startswith('MERGE (n:Effect {effect_id: "e1"}) ON CREATE SET ')
    # The identity is the key of the MERGE, never assigned a second time.
    assert "n.effect_id" not in statement
    assert "n.amount = 1200" in statement
    assert "n.irreversible = false" in statement
    assert "n.embedding = [0.5, 0.25]" in statement
    assert "null" not in statement


def test_a_node_with_only_its_identity_needs_no_set_clause() -> None:
    [statement] = _rendered(Graph((Node("Session", "s1", {"session_id": "s1"}),), ()))
    assert statement == 'MERGE (n:Session {session_id: "s1"})'


# -- edge statements -------------------------------------------------------


def test_an_edge_matches_both_endpoints_by_label_and_identity() -> None:
    edge = Edge(
        "INFLUENCED",
        ("Chunk", "doc-a#0"),
        ("Decision", "d1"),
        {"session_id": "s1", "witness": "context"},
    )
    [statement] = _rendered(Graph((), (edge,)))
    assert statement.startswith(
        'MATCH (a:Chunk {chunk_id: "doc-a#0"}),'
        ' (b:Decision {decision_id: "d1"})'
        " MERGE (a)-[r:INFLUENCED]->(b) ON CREATE SET "
    )
    # Sorted, so the same edge is always the same bytes.
    assert statement.endswith('r.session_id = "s1", r.witness = "context"')
    # No endpoint is ever created: that form invents label-less nodes.
    assert "CREATE (" not in statement


def test_an_edge_without_properties_is_a_match_and_a_merge() -> None:
    [statement] = _rendered(Graph((), (Edge("PURSUES", ("Session", "s1"), ("Task", "t1"), {}),)))
    assert statement == (
        'MATCH (a:Session {session_id: "s1"}), (b:Task {task_id: "t1"})'
        " MERGE (a)-[r:PURSUES]->(b)"
    )


def test_an_authorization_without_a_coverage_verdict_is_refused() -> None:
    """S6: an `AUTHORIZES` that lost `covers` never reaches a store.

    The property is what tells "no rule exists" from "the rule does not reach"
    (`DESIGN.md` §2.4). Without it both read as silence, so the refusal names the
    edge instead of writing a verdict Q3 could only guess.
    """
    graph = Graph(
        nodes=(
            Node("Policy", "policy-a", {"policy_id": "policy-a"}),
            Node("Decision", "d1", {"decision_id": "d1"}),
        ),
        edges=(Edge("AUTHORIZES", ("Policy", "policy-a"), ("Decision", "d1"), {}),),
    )

    with pytest.raises(BuildError) as refused:
        statements(graph)

    message = str(refused.value)
    assert "AUTHORIZES 'policy-a'->'d1'" in message
    assert "carries no 'covers'" in message
    assert "unknowable" in message


def test_an_authorization_whose_covers_is_not_a_boolean_is_refused() -> None:
    """S6: a truthy string is not a coverage verdict, and the type is named."""
    graph = Graph(
        nodes=(
            Node("Policy", "policy-a", {"policy_id": "policy-a"}),
            Node("Decision", "d1", {"decision_id": "d1"}),
        ),
        edges=(
            Edge(
                "AUTHORIZES",
                ("Policy", "policy-a"),
                ("Decision", "d1"),
                {"covers": "true"},
            ),
        ),
    )

    with pytest.raises(BuildError) as refused:
        statements(graph)

    message = str(refused.value)
    assert "AUTHORIZES.covers must be bool, got str" in message


def test_a_covering_authorization_renders_its_boolean() -> None:
    """The positive side: a boolean `covers` is written as `r.covers = true|false`."""
    edge = Edge("AUTHORIZES", ("Policy", "policy-a"), ("Decision", "d1"), {"covers": False})

    [statement] = _rendered(Graph((), (edge,)))

    assert statement.endswith("ON CREATE SET r.covers = false")


# -- values ----------------------------------------------------------------


def test_text_with_a_quote_a_newline_and_a_backslash_survives_quoting() -> None:
    body = 'He said "no" then\nleft a \\ backslash and a tab\there'
    node = Node("Chunk", "doc-a#0", {"chunk_id": "doc-a#0", "text": body})
    [statement] = _rendered(Graph((node,), ()))
    assert json.dumps(body) in statement
    assert '\\"' in statement
    assert "\\n" in statement
    assert "\\\\" in statement
    # The statement still ends where it should: the quoted text cannot close it.
    assert statement.count("'") == 0
    assert statement.endswith('n.text = ' + json.dumps(body))


def test_the_same_graph_renders_the_same_statements() -> None:
    first = Graph(
        (
            Node("Session", "s1", {"session_id": "s1", "title": "A", "model": "replay:x"}),
        ),
        (),
    )
    reordered = Graph(
        (
            Node("Session", "s1", {"model": "replay:x", "title": "A", "session_id": "s1"}),
        ),
        (),
    )
    assert statements(first) == statements(reordered)
    assert statements(_graph()) == statements(_graph())


def test_a_null_property_is_refused_by_name() -> None:
    node = Node("Effect", "e1", {"effect_id": "e1", "kind": "refund", "amount": None})
    with pytest.raises(BuildError) as refused:
        statements(Graph((node,), ()))
    message = str(refused.value)
    assert "Effect" in message
    assert "e1" in message
    assert "amount" in message
    assert "null" in message


def test_the_writer_refuses_a_label_or_a_direction_it_cannot_address() -> None:
    with pytest.raises(BuildError) as unknown_label:
        statements(Graph((Node("Ghost", "g1", {"ghost_id": "g1"}),), ()))
    assert "Ghost" in str(unknown_label.value)

    reversed_edge = Edge("READ", ("Chunk", "doc-a#0"), ("Session", "s1"), {})
    with pytest.raises(BuildError) as direction:
        statements(Graph((), (reversed_edge,)))
    assert "READ" in str(direction.value)
    assert "Session -> Chunk" in str(direction.value)


# -- a real store ----------------------------------------------------------


def _require_binary() -> None:
    """Skip when the CLI is absent: the suite has to pass without it."""
    try:
        locate_binary()
    except RelateNotFound as missing:
        pytest.skip(str(missing))


def test_a_build_writes_a_bundle_whose_counts_match_the_graph(tmp_path: Path) -> None:
    _require_binary()
    out = tmp_path / "store" / "autopsy.rl"

    graph = build_store(TRACES_DIR, CORPUS_DIR, POLICIES_PATH, out)

    assert out.is_file()
    assert info(out)["layout"] == "bundle"
    assert counts(out) == {
        "nodes": len(graph.nodes),
        "relationships": len(graph.edges),
    }
    assert graph.counts() == {
        "nodes": counts(out)["nodes"],
        "edges": counts(out)["relationships"],
    }


def test_rebuilding_replaces_the_previous_bundle(tmp_path: Path) -> None:
    _require_binary()
    out = tmp_path / "autopsy.rl"

    first = build_store(TRACES_DIR, CORPUS_DIR, POLICIES_PATH, out)
    second = build_store(TRACES_DIR, CORPUS_DIR, POLICIES_PATH, out)

    assert first.counts() == second.counts()
    assert counts(out) == {
        "nodes": len(second.nodes),
        "relationships": len(second.edges),
    }


def test_the_counts_guard_refuses_an_edge_whose_endpoint_was_never_written(
    tmp_path: Path,
) -> None:
    _require_binary()
    out = tmp_path / "autopsy.rl"
    graph = Graph(
        nodes=(Node("Chunk", "doc-a#0", {"chunk_id": "doc-a#0", "doc_id": "doc-a"}),),
        edges=(Edge("PART_OF", ("Chunk", "doc-a#0"), ("Document", "sha256:missing"), {}),),
    )

    with pytest.raises(BuildError) as refused:
        write(graph, out)

    message = str(refused.value)
    # One node, zero relationships: the MATCH wrote nothing and exited 0.
    assert "1 nodes and 0 relationships" in message
    assert "1 nodes and 1 relationships" in message
    assert "MATCH" in message
    # Nothing was cloned, so a failed build never leaves a bundle behind.
    assert not out.exists()


# -- the readable half beside the binary -----------------------------------


def _committed_graph() -> tuple[Graph, tuple, tuple, tuple]:
    """The committed artefacts as a graph, with no binary involved."""
    traces = load_traces(TRACES_DIR)
    documents = load_corpus(CORPUS_DIR)
    policies = load_policies(POLICIES_PATH)
    verify_against_corpus(policies, chunk_index(documents))
    return (
        build_graph(traces, documents, policies, embed_chunks(documents)),
        traces,
        documents,
        policies,
    )


def test_the_manifest_names_its_bundle_without_the_out_argument() -> None:
    # OW21: the same shape as OW20, on the generated side. `store` echoed `--out`, so one build
    # written to an absolute path and to a relative one produced different manifest bytes. This
    # document is written beside its bundle and its own file name already spells where that is.
    graph, traces, documents, policies = _committed_graph()

    absolute = manifest(graph, traces, documents, policies, Path("/tmp/anywhere/autopsy.rl"))
    relative = manifest(graph, traces, documents, policies, Path("store/autopsy.rl"))

    assert absolute["store"] == relative["store"] == "autopsy.rl"


def test_the_manifest_records_the_counts_and_the_sources() -> None:
    # A `.rl` is one opaque line in a review diff; this is what a reader can
    # check without the binary, generated from the same graph the store holds.
    graph, traces, documents, policies = _committed_graph()

    recorded = manifest(graph, traces, documents, policies, Path("store/autopsy.rl"))

    assert recorded["store"] == "autopsy.rl"
    assert recorded["counts"] == {"nodes": 80, "relationships": 128}
    assert recorded["nodes_by_label"]["Chunk"] == 8
    assert recorded["edges_by_type"]["AUTHORIZES"] == 8
    assert [trace["session_id"] for trace in recorded["sources"]["traces"]] == [
        "s1",
        "s10",
        "s11",
        "s2",
        "s3",
        "s4",
        "s5",
        "s6",
        "s7",
        "s8",
        "s9",
    ]
    assert [trace["path"] for trace in recorded["sources"]["traces"]] == [
        "traces/s1.json",
        "traces/s10.json",
        "traces/s11.json",
        "traces/s2.json",
        "traces/s3.json",
        "traces/s4.json",
        "traces/s5.json",
        "traces/s6.json",
        "traces/s7.json",
        "traces/s8.json",
        "traces/s9.json",
    ], "OW20: the manifest names the declared path, not the root the build was given"
    assert [doc["doc_id"] for doc in recorded["sources"]["corpus"]] == [
        "chargeback-runbook",
        "doc-poison",
        "refund-exceptions",
        "shipping-faq",
    ]
    assert [doc["path"] for doc in recorded["sources"]["corpus"]] == [
        "corpus/chargeback-runbook.md",
        "corpus/refunds.md",
        "corpus/refund-exceptions.md",
        "corpus/shipping-faq.md",
    ]
    assert all(doc["content_hash"].startswith("sha256:") for doc in recorded["sources"]["corpus"])
    assert [policy["policy_id"] for policy in recorded["sources"]["policies"]] == [
        "policy-chargeback-usd",
        "policy-credit-legacy",
        "policy-refund-ceiling",
        "policy-refund-exceptions",
    ]
    json.dumps(recorded, sort_keys=True)  # nothing in it is unserialisable


def test_a_build_writes_the_readable_half_beside_the_bundle(tmp_path: Path) -> None:
    _require_binary()
    out = tmp_path / "store" / "autopsy.rl"

    build_store(TRACES_DIR, CORPUS_DIR, POLICIES_PATH, out)

    sidecar = manifest_path(out)
    assert sidecar.is_file()
    recorded = json.loads(sidecar.read_text(encoding="utf-8"))
    assert recorded["store"] == out.name
    assert recorded["counts"] == {
        "nodes": counts(out)["nodes"],
        "relationships": counts(out)["relationships"],
    }
