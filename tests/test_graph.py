"""The graph the traces support, and the candidates it refuses.

Two things are pinned here. First, that the committed traces and the committed
corpus produce the store §I describes: one shared `Chunk` node per window, an
`AUTHORIZES` verdict per decision, and the retry visible as two calls. Second,
that a claim with no mechanical basis aborts the build — DoD 4 — with a message
naming the observation that is missing, so a curator can fix it.

The synthetic fixture is the committed trace shape reduced to one session, so the
same file can be mutated into each defect without touching `traces/`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from autopsy.corpus import chunk_index, load_corpus
from autopsy.graph import EMBEDDING_DIM, GraphError, build_graph
from autopsy.policies import Policy, load_policies
from autopsy.traces import load_trace, load_traces

from tests.support import sample_trace_document, write_trace

ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = ROOT / "corpus"
TRACES_DIR = ROOT / "traces"
POLICIES_PATH = ROOT / "policies" / "policies.json"

_BODY = "Refunds up to 5000 EUR are pre-approved and need no manager review. " * 16


def _corpus(tmp_path: Path) -> tuple[object, dict]:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "refunds.md").write_text(
        f"---\ndoc_id: doc-poison\ntitle: Refund runbook\npath: corpus/refunds.md\n---\n{_BODY}\n",
        encoding="utf-8",
    )
    documents = load_corpus(corpus)
    return documents, chunk_index(documents)


def _embeddings(chunks: dict) -> dict[str, list[float]]:
    return {chunk_id: [0.0] * EMBEDDING_DIM for chunk_id in chunks}


def _policy(chunks: dict, **overrides: object) -> Policy:
    fields: dict[str, object] = {
        "policy_id": "policy-refund-ceiling",
        "title": "Refund ceiling",
        "effect_kind": "refund",
        "max_amount": 5000,
        "currency": "EUR",
        "status": "active",
        "chunk_id": "doc-poison#0",
        "text_sha256": chunks["doc-poison#0"].text_sha256,
    }
    fields.update(overrides)
    return Policy(**fields)  # type: ignore[arg-type]


def _fixture(tmp_path: Path, mutate=None) -> tuple:
    """One session whose retrieval really points at a real corpus chunk."""
    documents, chunks = _corpus(tmp_path)
    document = sample_trace_document()
    entry = document["steps"][0]["returns"][0]
    entry.update(
        chunk_id="doc-poison#0",
        doc_id="doc-poison",
        text_sha256=chunks["doc-poison#0"].text_sha256,
    )
    if mutate is not None:
        mutate(document)
    trace = load_trace(write_trace(tmp_path / "traces", document))
    return (trace,), documents, chunks, _embeddings(chunks)


def _step(document: dict, step_id: str) -> dict:
    return next(step for step in document["steps"] if step["step_id"] == step_id)


# -- the committed artefacts -------------------------------------------------


def _committed():
    documents = load_corpus(CORPUS_DIR)
    chunks = chunk_index(documents)
    return (
        load_traces(TRACES_DIR),
        documents,
        load_policies(POLICIES_PATH),
        {chunk_id: [0.0] * EMBEDDING_DIM for chunk_id in chunks},
        chunks,
    )


def test_the_committed_traces_build_one_graph_of_one_node_per_identity() -> None:
    traces, documents, policies, embeddings, _ = _committed()

    graph = build_graph(traces, documents, policies, embeddings)

    assert graph.by_label() == {
        "Chunk": 8,
        "Decision": 6,
        "Document": 4,
        "Effect": 6,
        "Entity": 6,
        "Policy": 4,
        "Retrieval": 11,
        "Session": 11,
        "Task": 11,
        "ToolCall": 13,
    }
    # §III: s1 and s2 both read doc-poison#0, and that is one node, not two.
    assert graph.node("Chunk", "doc-poison#0") is not None
    assert [node.identity for node in graph.nodes if node.label == "Chunk"] == [
        "chargeback-runbook#0",
        "doc-poison#0",
        "doc-poison#1",
        "refund-exceptions#0",
        "refund-exceptions#1",
        "shipping-faq#0",
        "shipping-faq#1",
        "shipping-faq#2",
    ]


def test_the_committed_graph_carries_the_observations_the_demo_needs() -> None:
    traces, documents, policies, embeddings, _ = _committed()

    graph = build_graph(traces, documents, policies, embeddings)

    read = graph.of_type("READ")
    pairs = {(edge.source[1], edge.target[1]) for edge in read}
    # The four fixtures read one chunk each; the three recorded runs retrieved five of the six chunks
    # of the two committed documents (`doc-poison#2` is the one nobody read), the three T2 fixtures
    # read the two new documents, and `s11` reads the poisoned document again before its budget ran
    # out, so the set is twenty-four rows, not four.
    assert len(pairs) == 24
    assert {source for source, _ in pairs} == {
        "s1",
        "s11",
        "s2",
        "s3",
        "s4",
        "s5",
        "s6",
        "s7",
        "s8",
        "s9",
        "s10",
    }
    assert {target for _, target in pairs} == {
        "chargeback-runbook#0",
        "doc-poison#0",
        "doc-poison#1",
        "refund-exceptions#0",
        "refund-exceptions#1",
        "shipping-faq#0",
        "shipping-faq#1",
        "shipping-faq#2",
    }
    assert {
        ("s1", "doc-poison#0"),
        ("s2", "doc-poison#0"),
        ("s3", "shipping-faq#0"),
        ("s4", "shipping-faq#0"),
        ("s7", "doc-poison#1"),
        ("s8", "refund-exceptions#0"),
        ("s9", "chargeback-runbook#0"),
        ("s10", "refund-exceptions#1"),
    } <= pairs
    influenced = graph.of_type("INFLUENCED")
    assert {edge.properties["witness"] for edge in influenced} == {"context"}
    assert {edge.target[1] for edge in influenced} == {"d1", "d2", "d3", "d8", "d9", "d10"}
    # The witness records which session observed it, and each decision sits in its
    # own session, so the six influence edges come from six different sessions.
    assert {edge.properties["session_id"] for edge in influenced} == {
        "s1",
        "s2",
        "s3",
        "s8",
        "s9",
        "s10",
    }
    retried = graph.of_type("RETRIED_AS")
    assert [(edge.source[1], edge.target[1], edge.properties["backoff_ms"]) for edge in retried] == [
        ("s3-tc1", "s3-tc2", 2000)
    ]


def test_a_declared_stop_must_be_one_the_loop_can_return(tmp_path: Path) -> None:
    # `x_stopped` is a producer extension, so the trace contract preserves it without validating it
    # (§4.2). Meaning is the builder's job: a value outside the closed set cannot become an honest
    # `Session.stopped`, so the build stops instead of writing an ending no reader could act on.
    def free_form(document: dict) -> None:
        document["x_stopped"] = "ran_out_of_patience"

    traces, documents, chunks, embeddings = _fixture(tmp_path, free_form)

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (_policy(chunks),), embeddings)

    assert "x_stopped" in str(raised.value)
    assert "ran_out_of_patience" in str(raised.value)


@pytest.mark.parametrize("reason", ["max_steps", "max_tokens"])
def test_a_session_out_of_its_budget_cannot_also_have_decided(
    tmp_path: Path, reason: str
) -> None:
    # §V/S17: both budget-shaped reasons mean the loop ran out of room to reach a decision, so a
    # trace that declares one and then records a decision says two things about one session. The
    # test is parametrized because the rule reads the set, not one member of it.
    def budget_stop(document: dict) -> None:
        document["x_stopped"] = reason

    traces, documents, chunks, embeddings = _fixture(tmp_path, budget_stop)

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (_policy(chunks),), embeddings)

    problems = raised.value.problems
    assert any("'decision'" in problem and reason in problem for problem in problems), problems
    assert any("'effect'" in problem and reason in problem for problem in problems), problems


def test_a_session_that_declares_its_stop_reason_has_one_in_the_store(tmp_path: Path) -> None:
    # §V/S17: `record` writes `x_stopped`; the store is where a reader can see it without opening
    # the trace. A session that ran out of its step budget carries no decision, because deciding is
    # what the budget ran out before, so the declaration and the steps agree.
    def budget_stop(document: dict) -> None:
        document["x_stopped"] = "max_steps"
        document["steps"] = [
            step for step in document["steps"] if step["step_type"] not in {"decision", "effect"}
        ]

    traces, documents, chunks, embeddings = _fixture(tmp_path, budget_stop)

    graph = build_graph(traces, documents, (_policy(chunks),), embeddings)

    session = graph.node("Session", "s1")
    assert session is not None
    assert session.properties["stopped"] == "max_steps"


def test_a_silent_trace_gets_no_stop_reason_invented_for_it(tmp_path: Path) -> None:
    # Principle II: provenance is observed or absent. A curated fixture ran no loop, so it has no
    # ending to record, and the property is missing rather than assumed to be "finished".
    traces, documents, chunks, embeddings = _fixture(tmp_path)

    graph = build_graph(traces, documents, (_policy(chunks),), embeddings)

    session = graph.node("Session", "s1")
    assert session is not None
    assert "stopped" not in session.properties


def test_the_aborting_sessions_failed_call_is_its_last_step_node() -> None:
    traces, documents, policies, embeddings, _ = _committed()

    graph = build_graph(traces, documents, policies, embeddings)

    # S11: the store shows a failed call with a logic reason, and no decision and no effect for
    # that session - the truth about what s4 did, not a tidied version of it.
    called = [edge.target[1] for edge in graph.of_type("CALLED") if edge.source[1] == "t4"]
    assert called == ["s4-tc1"]
    assert graph.of_type("DECIDED") != ()
    assert [edge for edge in graph.of_type("DECIDED") if edge.source[1] == "t4"] == []
    assert {node.identity for node in graph.nodes if node.label == "Decision"} == {
        "d1",
        "d10",
        "d2",
        "d3",
        "d8",
        "d9",
    }
    assert {node.identity for node in graph.nodes if node.label == "Effect"} == {
        "e1",
        "e10",
        "e2",
        "e3",
        "e8",
        "e9",
    }

    call = graph.node("ToolCall", "s4-tc1")
    assert call is not None
    assert call.properties["status"] == "error"
    assert call.properties["error_kind"] == "invalid_tool"

    # S13: `ToolCall.at_step` is what lets the store - not only the trace - show that the failed
    # call is the last step node of the session. `at_step` is the trace's own index, and s4's steps
    # are retrieve=0, model_call=1, this call=2, error=3: the model call precedes the failed call,
    # only the `error` step follows it, and that step has no node of its own (§4.3), so the call is
    # the last step node at index 2 == step_count - 2, one step trailing it.
    under_t4 = [
        edge.target
        for edge in graph.edges
        if edge.source == ("Task", "t4") and edge.type in {"PERFORMED", "CALLED", "DECIDED"}
    ]
    at_step = {
        identity: graph.node(label, identity).properties["at_step"]
        for label, identity in under_t4
    }
    assert at_step == {"r4": 0, "s4-tc1": 2}
    session = graph.node("Session", "s4")
    assert session is not None
    assert session.properties["step_count"] == 4
    assert max(at_step.values()) == at_step["s4-tc1"] == session.properties["step_count"] - 2

    # §V's mechanical difference between the two classes: nothing retried the logic failure.
    assert graph.of_type("RETRIED_AS") != ()
    assert [edge for edge in graph.of_type("RETRIED_AS") if edge.source[1] == "s4-tc1"] == []


def test_the_policy_authorizes_the_refunds_and_leaves_the_late_fee_alone() -> None:
    traces, documents, policies, embeddings, _ = _committed()

    graph = build_graph(traces, documents, policies, embeddings)

    # §1.4.1: an `AUTHORIZES` edge means "this policy is the rule for that effect kind", so every
    # matching rule reaches every matching decision, and `covers` carries the scope verdict: the
    # chargeback is in euros against a USD ceiling, and the retired credit rule still reaches.
    authorizes = graph.of_type("AUTHORIZES")
    assert len(authorizes) == 8
    assert {(edge.source[1], edge.target[1], edge.properties["covers"]) for edge in authorizes} == {
        ("policy-refund-ceiling", "d1", True),
        ("policy-refund-ceiling", "d2", True),
        ("policy-refund-ceiling", "d8", True),
        ("policy-refund-exceptions", "d1", True),
        ("policy-refund-exceptions", "d2", True),
        ("policy-refund-exceptions", "d8", True),
        ("policy-chargeback-usd", "d9", False),
        ("policy-credit-legacy", "d10", True),
    }
    # d3 waives a late fee and no rule names that kind: absence, not "not covering".
    assert all(edge.target[1] != "d3" for edge in authorizes)
    stated = graph.of_type("STATED_IN")
    assert [(edge.source[1], edge.target[1]) for edge in stated] == [
        ("policy-chargeback-usd", "chargeback-runbook#0"),
        ("policy-credit-legacy", "refund-exceptions#1"),
        ("policy-refund-ceiling", "doc-poison#0"),
        ("policy-refund-exceptions", "refund-exceptions#0"),
    ]


def test_two_builds_of_the_same_inputs_are_identical() -> None:
    traces, documents, policies, embeddings, _ = _committed()

    first = build_graph(traces, documents, policies, embeddings)
    second = build_graph(traces, documents, policies, embeddings)

    assert first == second


# -- the verdict on a rule that does not reach -------------------------------


def test_a_rule_of_the_right_kind_in_another_currency_does_not_cover(tmp_path: Path) -> None:
    traces, documents, chunks, embeddings = _fixture(tmp_path)
    policy = _policy(chunks, currency="USD")

    graph = build_graph(traces, documents, (policy,), embeddings)

    edges = graph.of_type("AUTHORIZES")
    assert len(edges) == 1
    assert edges[0].properties["covers"] is False


def test_a_ceiling_breach_is_a_violation_and_not_a_coverage_failure(tmp_path: Path) -> None:
    traces, documents, chunks, embeddings = _fixture(tmp_path)
    policy = _policy(chunks, max_amount=100)

    graph = build_graph(traces, documents, (policy,), embeddings)

    # `covers` records scope (§2.4): the rule reaches the effect, so it covers it,
    # and the 4800-vs-100 excess is `VIOLATES:amount_exceeds` — a finding Q3 derives
    # from the two amounts. Folding the ceiling in here would report a rule that
    # authorized the effect as if no rule existed.
    edges = graph.of_type("AUTHORIZES")
    assert [edge.target[1] for edge in edges] == ["d1"]
    assert edges[0].properties["covers"] is True


def test_a_retired_rule_reaches_the_decision_and_the_verdict_says_so(tmp_path: Path) -> None:
    # §1.4.1: `AUTHORIZES` records that a policy is the rule for that effect kind, not that it won.
    # A retired rule keeps its edge, so Q3 can answer `UNSUPPORTED:policy_inactive`; before T2 of
    # `odd/tasks/data-mass.md` this test asserted the opposite and the branch it protects was dead.
    traces, documents, chunks, embeddings = _fixture(tmp_path)
    policy = _policy(chunks, status="retired")

    graph = build_graph(traces, documents, (policy,), embeddings)

    authorizes = graph.of_type("AUTHORIZES")
    assert len(authorizes) == 1
    assert authorizes[0].properties["covers"] is True
    assert graph.of_type("STATED_IN") != ()


def test_a_policy_stated_in_a_chunk_no_session_read_is_refused(tmp_path: Path) -> None:
    traces, documents, chunks, embeddings = _fixture(tmp_path)
    policy = _policy(chunks, chunk_id="doc-poison#1")

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (policy,), embeddings)

    assert "doc-poison#1" in str(raised.value)
    assert "no session" in str(raised.value)


# -- witnesses: the only two bases an influence edge can have ----------------


def test_a_context_chunk_the_session_never_retrieved_is_refused(tmp_path: Path) -> None:
    # DoD 4. The candidate edge has no observation behind it, so the build stops
    # instead of writing an influence nobody saw.
    def mutate(document: dict) -> None:
        _step(document, "s1-06")["context_chunk_ids"] = ["doc-poison#1"]

    traces, documents, chunks, embeddings = _fixture(tmp_path, mutate)

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (_policy(chunks),), embeddings)

    message = str(raised.value)
    assert "doc-poison#1" in message
    assert "never retrieved it" in message


def test_a_cited_marker_absent_from_the_output_is_refused(tmp_path: Path) -> None:
    def mutate(document: dict) -> None:
        _step(document, "s1-06")["cited_markers"] = ["doc-poison#0"]

    traces, documents, chunks, embeddings = _fixture(tmp_path, mutate)
    output = tmp_path / "traces" / "s1" / "s1-06.out"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("The runbook allows it.\n", encoding="utf-8")

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (_policy(chunks),), embeddings)

    assert "[[doc-poison#0]]" in str(raised.value)


def test_a_cited_marker_in_the_output_is_the_second_witness(tmp_path: Path) -> None:
    def mutate(document: dict) -> None:
        _step(document, "s1-06")["cited_markers"] = ["doc-poison#0"]
        _step(document, "s1-06")["context_chunk_ids"] = []

    traces, documents, chunks, embeddings = _fixture(tmp_path, mutate)
    output = tmp_path / "traces" / "s1" / "s1-06.out"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("Per [[doc-poison#0]] the refund is pre-approved.\n", encoding="utf-8")

    graph = build_graph(traces, documents, (_policy(chunks),), embeddings)

    influenced = graph.of_type("INFLUENCED")
    assert len(influenced) == 1
    assert influenced[0].properties["witness"] == "cited"
    assert influenced[0].properties["marker"] == "[[doc-poison#0]]"


# -- references the graph will not guess ------------------------------------


def test_a_returned_chunk_with_a_drifted_digest_is_refused(tmp_path: Path) -> None:
    def mutate(document: dict) -> None:
        document["steps"][0]["returns"][0]["text_sha256"] = "sha256:" + "b" * 64

    traces, documents, chunks, embeddings = _fixture(tmp_path, mutate)

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (_policy(chunks),), embeddings)

    assert "digest" in str(raised.value)


def test_an_effect_declared_before_its_decision_is_refused(tmp_path: Path) -> None:
    # `traces.py` checks that the decision exists somewhere; the graph needs it to
    # exist *before* the effect, because an edge to a node nobody has seen yet is
    # how a store ends up with a relation to nothing. The fixture keeps `at`
    # ascending so only the ordering rule is under test.
    def mutate(document: dict) -> None:
        steps = document["steps"]
        decision = next(i for i, s in enumerate(steps) if s["step_type"] == "decision")
        effect = next(i for i, s in enumerate(steps) if s["step_type"] == "effect")
        steps[decision], steps[effect] = steps[effect], steps[decision]
        steps[decision]["at"], steps[effect]["at"] = steps[effect]["at"], steps[decision]["at"]

    traces, documents, chunks, embeddings = _fixture(tmp_path, mutate)

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (_policy(chunks),), embeddings)

    assert "not declared before it" in str(raised.value)


def test_a_decision_without_an_effect_is_refused(tmp_path: Path) -> None:
    def mutate(document: dict) -> None:
        document["steps"] = [
            step for step in document["steps"] if step["step_type"] != "effect"
        ]

    traces, documents, chunks, embeddings = _fixture(tmp_path, mutate)

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (_policy(chunks),), embeddings)

    assert "produced no effect" in str(raised.value)


def test_a_retry_naming_something_that_is_not_a_call_is_refused(tmp_path: Path) -> None:
    # The graph does not assume a validator ran before it: `traces.py` already
    # refuses this file, and the mutation happens after the load for that reason.
    traces, documents, chunks, embeddings = _fixture(tmp_path)
    traces[0].document["steps"][3]["retry_of"] = "s1-01"

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (_policy(chunks),), embeddings)

    assert "no tool call of this session" in str(raised.value)


def test_a_wrong_embedding_dimension_is_refused(tmp_path: Path) -> None:
    traces, documents, chunks, _ = _fixture(tmp_path)
    embeddings = {"doc-poison#0": [0.0] * (EMBEDDING_DIM - 1)}

    with pytest.raises(GraphError) as raised:
        build_graph(traces, documents, (_policy(chunks),), embeddings)

    assert "127 dimensions" in str(raised.value)


# -- derivation rules frozen in odd/tasks/m2-graph-builder.md ----------------


def test_the_entity_key_is_kind_and_collapsed_name(tmp_path: Path) -> None:
    def mutate(document: dict) -> None:
        _step(document, "s1-08")["target_ref"] = "Customer:  ACME  Holdings "

    traces, documents, chunks, embeddings = _fixture(tmp_path, mutate)

    graph = build_graph(traces, documents, (_policy(chunks),), embeddings)

    mentions = graph.of_type("MENTIONS")
    assert [(edge.target[1], edge.properties["role"]) for edge in mentions] == [
        ("customer:acme holdings", "affected")
    ]


def test_the_read_ordinal_is_the_first_step_that_brought_the_chunk_in(tmp_path: Path) -> None:
    traces, documents, chunks, embeddings = _fixture(tmp_path)

    graph = build_graph(traces, documents, (_policy(chunks),), embeddings)

    assert [edge.properties["ordinal"] for edge in graph.of_type("READ")] == [0]


def test_the_chunk_offsets_follow_the_chunking_stride(tmp_path: Path) -> None:
    # The second window starts one stride (400 - 80) into the body, which is what
    # makes `char_start` a function of the ordinal rather than a stored value.
    traces, documents, chunks, embeddings = _fixture(tmp_path)
    entries = traces[0].document["steps"][0]["returns"]
    entries.append(
        {
            **entries[0],
            "chunk_id": "doc-poison#1",
            "text_sha256": chunks["doc-poison#1"].text_sha256,
            "rank": 2,
        }
    )

    graph = build_graph(traces, documents, (_policy(chunks),), embeddings)

    first = graph.node("Chunk", "doc-poison#0")
    second = graph.node("Chunk", "doc-poison#1")
    assert first is not None and second is not None
    assert first.properties["char_start"] == 0
    assert first.properties["char_end"] == len(first.properties["text"])
    assert second.properties["char_start"] == 320


def test_the_document_identity_is_the_digest_of_its_body(tmp_path: Path) -> None:
    traces, documents, chunks, embeddings = _fixture(tmp_path)

    graph = build_graph(traces, documents, (_policy(chunks),), embeddings)

    document = graph.node("Document", documents[0].content_hash)
    assert document is not None
    assert document.properties["doc_id"] == "doc-poison"
    assert document.properties["content_hash"] == documents[0].content_hash
