"""Turn a `Graph` into a Relate store, one verified statement at a time.

Two halves, split on purpose. `statements()` is a pure function from a graph to
the exact Cypher a build runs, so the shapes that can silently corrupt a store
are testable on a machine with no `relate` binary (`AGENTS.md` "Tests"), and so
"two builds agree" can be checked as a comparison of two tuples rather than two
binaries. `write()` is the only place in the project that creates a store, and
it reaches Relate solely through `autopsy.store`: argv lists, no shell, one
statement per invocation, `--safe` on every write.

Two shapes follow from `DESIGN.md` §0/§1.1 and are not stylistic choices:

- **A node is `MERGE`d on its identity property and everything else is
  `ON CREATE SET`.** The identity is the key the `UNIQUE` constraint enforces,
  so a rerun finds the node instead of duplicating it, and a second sighting
  never rewrites what the first one observed.
- **An edge `MATCH`es both endpoints by label and identity, then `MERGE`s the
  relationship.** A variable does not survive the statement, and the naive form
  `CREATE (a)-[:T]->(b)` with unbound variables silently creates two label-less
  nodes and exits 0 (observed). A `MATCH` that finds nothing is just as quiet,
  which is why the build compares the finished store's counts with the graph's
  and refuses a store that lost rows.
"""

from __future__ import annotations

import json
import math
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from autopsy.corpus import Document, chunk_index, load_corpus
from autopsy.embed import embed_chunks
from autopsy.graph import EDGE_NAMES, IDENTITIES, Edge, Graph, Node, build_graph
from autopsy.policies import Policy, load_policies, verify_against_corpus
from autopsy.store import RelateError, clone, counts, execute
from autopsy.traces import Trace, load_traces

#: The readable half of the store: counts, labels and the digests of what produced
#: the bundle, written beside it. A `.rl` is one opaque line in a review diff, so
#: without this file the only record of its contents is a commit message.
MANIFEST_SUFFIX = ".manifest.json"

#: Properties a relationship cannot be written without, with their type. `covers`
#: decides every coverage verdict Q3 prints (`DESIGN.md` §2.4), and its whole
#: purpose is to separate "no rule exists" (no edge at all) from "the rule does
#: not reach" (`covers: false`). An `AUTHORIZES` edge that lost the property would
#: collapse those two into the same silence, so the last gate before the store —
#: where no edge producer can skip it — refuses the build instead of writing an
#: edge whose verdict is unknowable.
REQUIRED_EDGE_PROPERTIES: Mapping[str, tuple[tuple[str, type], ...]] = {
    "AUTHORIZES": (("covers", bool),),
}

#: `DESIGN.md` §1.4's DDL block, verbatim and in order: ten uniqueness
#: constraints, one range index, one vector index. Quoted rather than generated
#: because it was executed as-is against a fresh store (12/12, exit 0 under
#: `--safe`); a generator that drifted from this text would be a new, unverified
#: DDL. `chunk_doc_id` exists only because the vector index filters on it, and
#: the vector index declares its 128 dimensions here, once.
DDL: tuple[str, ...] = (
    "CREATE CONSTRAINT session_id_unique        IF NOT EXISTS FOR (s:Session)   REQUIRE s.session_id   IS UNIQUE",
    "CREATE CONSTRAINT task_id_unique           IF NOT EXISTS FOR (t:Task)      REQUIRE t.task_id      IS UNIQUE",
    "CREATE CONSTRAINT document_hash_unique     IF NOT EXISTS FOR (d:Document)  REQUIRE d.content_hash IS UNIQUE",
    "CREATE CONSTRAINT chunk_id_unique          IF NOT EXISTS FOR (c:Chunk)     REQUIRE c.chunk_id     IS UNIQUE",
    "CREATE CONSTRAINT retrieval_id_unique      IF NOT EXISTS FOR (r:Retrieval) REQUIRE r.retrieval_id IS UNIQUE",
    "CREATE CONSTRAINT toolcall_id_unique       IF NOT EXISTS FOR (t:ToolCall)  REQUIRE t.call_id      IS UNIQUE",
    "CREATE CONSTRAINT decision_id_unique       IF NOT EXISTS FOR (d:Decision)  REQUIRE d.decision_id  IS UNIQUE",
    "CREATE CONSTRAINT effect_id_unique         IF NOT EXISTS FOR (e:Effect)    REQUIRE e.effect_id    IS UNIQUE",
    "CREATE CONSTRAINT policy_id_unique         IF NOT EXISTS FOR (p:Policy)    REQUIRE p.policy_id    IS UNIQUE",
    "CREATE CONSTRAINT entity_key_unique        IF NOT EXISTS FOR (e:Entity)    REQUIRE e.entity_key   IS UNIQUE",
    "CREATE INDEX chunk_doc_id                  IF NOT EXISTS FOR (c:Chunk)     ON (c.doc_id)",
    "CREATE VECTOR INDEX chunk_embedding        IF NOT EXISTS FOR (c:Chunk)     ON (c.embedding)\n"
    "  WITH [c.doc_id]\n"
    "  OPTIONS {indexConfig: {`vector.dimensions`: 128, `vector.similarity_function`: 'cosine'}}",
)


class BuildError(ValueError):
    """The writer cannot turn this graph into a store, and says why."""


def literal(value: Any, *, where: str) -> str:
    """Render one Python value as the Cypher literal `DESIGN.md` §1.5 allows.

    Strings are JSON-encoded, so a quote, a backslash or a newline in the text a
    model read survives the trip into the store instead of ending the statement
    early. Booleans, integers, floats and lists of those are written as-is;
    everything else is refused, and so is ``None``: `MERGE` with a null property
    is an error in Relate (observed, exit 1), and writing a null would be a claim
    that a property exists, which `DESIGN.md` §1.5 forbids.

    ``where`` names the property in the error, because a build that refuses a
    graph has to say which value nobody could write.
    """
    if value is None:
        raise BuildError(
            f"{where}: null is never written; an absent property is omitted, not stored as null"
        )
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        # `ensure_ascii=False` keeps the text as the UTF-8 bytes it came from;
        # JSON's own escapes handle quote, backslash and newline.
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise BuildError(f"{where}: {value!r} is not a finite number")
        return repr(value)
    if isinstance(value, (list, tuple)):
        items = ", ".join(
            literal(item, where=f"{where}[{index}]") for index, item in enumerate(value)
        )
        return f"[{items}]"
    raise BuildError(f"{where}: {type(value).__name__} has no Cypher literal in this schema")


def statements(graph: Graph) -> tuple[str, ...]:
    """Render the whole store as statements, in the order the build runs them.

    Deterministic by construction: the DDL in its verified order, then one
    statement per node in `graph.nodes` order, then one per edge, with each
    statement's properties sorted by name. Same graph, same tuple — which is
    what makes the determinism check of `PLAN.md` §2 a comparison of structures
    rather than of a binary that belongs to Relate.
    """
    rendered: list[str] = list(DDL)
    for node in graph.nodes:
        rendered.append(_node_statement(node))
    for edge in graph.edges:
        rendered.append(_edge_statement(edge))
    return tuple(rendered)


def write(
    graph: Graph,
    out: str | Path,
    *,
    binary: str | Path | None = None,
) -> Path:
    """Write ``graph`` into the single-file bundle at ``out``.

    The order of operations is the build contract of `DESIGN.md` §1.1:

    1. A directory store in a fresh temporary directory. Its path is never
       pre-created, because Relate refuses a store directory it did not create
       (§0.2); the temporary *parent* is ours, and it goes away with the build.
    2. Every statement, one invocation each, under ``--safe``. The first
       refusal stops the build naming the statement index, and the scratch store
       is discarded, so a half-written store is never cloned.
    3. The finished store's node and relationship counts are compared with the
       graph's. This is the guard for a silently skipped `MATCH`: an edge whose
       endpoint is missing writes nothing and exits 0.
    4. Only then is the previous bundle removed, and cloned. Removing it earlier
       would destroy the committed artefact of a build that then failed.
    5. The clone's own counts are compared again, because a bundle is a
       different storage layout and the numbers are what the report trusts.
    """
    destination = Path(out)
    expected = {"nodes": len(graph.nodes), "relationships": len(graph.edges)}
    rendered = statements(graph)

    with tempfile.TemporaryDirectory(prefix="autopsy-build-") as scratch_root:
        scratch = Path(scratch_root) / "store"
        for index, statement in enumerate(rendered, start=1):
            try:
                execute(scratch, statement, binary=binary)
            except RelateError as error:
                raise BuildError(
                    f"statement {index} of {len(rendered)} failed ({_excerpt(statement)}):"
                    f" {error}"
                ) from error

        written = _compared_counts(scratch, expected, binary=binary, side="the scratch store")

        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            # `clone` refuses an existing destination (§0.2), and rebuilding the
            # committed bundle is the documented workflow of S1.
            destination.unlink()
        clone(scratch, destination, binary=binary)

    _compared_counts(destination, written, binary=binary, side="the bundle")
    return destination


def manifest(
    graph: Graph,
    traces: Sequence[Trace],
    documents: Sequence[Document],
    policies: Sequence[Policy],
    store: str | Path,
) -> dict[str, Any]:
    """The store's readable half, written beside the bundle.

    A `.rl` bundle is a binary artefact: in a pull request diff it is one opaque
    line, so the counts, the labels and the digests of what produced it would
    otherwise only exist in a commit message nobody re-reads. This is generated,
    never hand-written, so it cannot drift from the store it describes.

    Everything here is sorted, so two builds of the same artefacts produce the
    same document (PLAN §2: equality of what queries answer, not of bytes).

    `store` names the bundle by file name, not by the `--out` argument (OW21):
    this document is written beside its bundle and its own file name already
    spells where that is, so repeating the invocation only made one build
    produce two different manifests.
    """
    return {
        "format": "autopsy-store-manifest/1",
        "store": Path(store).name,
        "layout": "bundle",
        "counts": {"nodes": len(graph.nodes), "relationships": len(graph.edges)},
        "nodes_by_label": graph.by_label(),
        "edges_by_type": graph.by_type(),
        "sources": {
            "traces": [
                {
                    "path": trace.declared_path,
                    "session_id": str(trace.session_id),
                    "trace_version": int(trace.document["trace_version"]),
                    "steps": len(trace.steps),
                }
                for trace in sorted(traces, key=lambda item: str(item.session_id))
            ],
            "corpus": [
                {
                    "doc_id": document.doc_id,
                    "path": document.declared_path,
                    "title": document.title,
                    "content_hash": document.content_hash,
                    "chunks": len(document.chunks),
                }
                for document in sorted(documents, key=lambda item: item.doc_id)
            ],
            "policies": [
                {
                    "policy_id": policy.policy_id,
                    "effect_kind": policy.effect_kind,
                    "max_amount": policy.max_amount,
                    "currency": policy.currency,
                    "status": policy.status,
                    "chunk_id": policy.chunk_id,
                }
                for policy in sorted(policies, key=lambda item: item.policy_id)
            ],
        },
    }


def manifest_path(store: str | Path) -> Path:
    """Where the readable half lives for a given bundle."""
    return Path(f"{store}{MANIFEST_SUFFIX}")


def _record(store: Path, document: dict[str, Any]) -> Path:
    path = manifest_path(store)
    path.write_text(
        json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def build_store(
    traces_dir: str | Path,
    corpus_dir: str | Path,
    policies_path: str | Path,
    out: str | Path,
    *,
    binary: str | Path | None = None,
) -> Graph:
    """Load the committed artefacts, derive the graph, write the store.

    The order matters. Traces, corpus and policies are validated before any
    statement runs, and the policies are checked against the corpus digests here
    because a rule that outlived its text would otherwise be written as if the
    document still said it. Embeddings cover every chunk of the corpus (§6.3),
    so the vector space does not move when a trace starts citing another
    document.
    """
    traces = load_traces(traces_dir)
    documents = load_corpus(corpus_dir)
    policies = load_policies(Path(policies_path))
    verify_against_corpus(policies, chunk_index(documents))
    graph = build_graph(traces, documents, policies, embed_chunks(documents))
    destination = write(graph, out, binary=binary)
    _record(destination, manifest(graph, traces, documents, policies, destination))
    return graph


def _node_statement(node: Node) -> str:
    """`MERGE` one node on its identity key, then set what the first sighting saw."""
    identity_property = IDENTITIES.get(node.label)
    if identity_property is None:
        raise BuildError(f"{node.label}: unknown node label; the DDL constrains no such node")
    where = f"{node.label} {node.identity!r}"
    key = literal(node.identity, where=f"{where}.{identity_property}")
    assignments = [
        f"n.{name} = {literal(value, where=f'{where}.{name}')}"
        for name, value in sorted(node.properties.items())
        if name != identity_property
    ]
    statement = f"MERGE (n:{node.label} {{{identity_property}: {key}}})"
    if assignments:
        statement += " ON CREATE SET " + ", ".join(assignments)
    return statement


def _edge_statement(edge: Edge) -> str:
    """`MATCH` both endpoints by label and identity, then `MERGE` the edge.

    The extra variables are what make the endpoints exist: a `CREATE` with
    unbound variables silently invents label-less nodes (observed), and a
    generated script must not be able to do that. `--safe` refuses the same
    shape a second time at the CLI, which is why the guard has two layers.
    """
    expected = EDGE_NAMES.get(edge.type)
    if expected is None:
        raise BuildError(f"{edge.type}: unknown relationship type")
    if (edge.source[0], edge.target[0]) != expected:
        raise BuildError(
            f"{edge.type}: expected {expected[0]} -> {expected[1]},"
            f" got {edge.source[0]} -> {edge.target[0]}"
        )
    where = f"{edge.type} {edge.source[1]!r}->{edge.target[1]!r}"
    for name, value_type in REQUIRED_EDGE_PROPERTIES.get(edge.type, ()):
        value = edge.properties.get(name)
        if value is None:
            raise BuildError(
                f"{where}: {edge.type} carries no {name!r}; the coverage verdict would be"
                f" unknowable, so the build refuses it"
            )
        if not isinstance(value, value_type):
            raise BuildError(
                f"{where}: {edge.type}.{name} must be {value_type.__name__},"
                f" got {type(value).__name__}"
            )
    source_identity = IDENTITIES[edge.source[0]]
    target_identity = IDENTITIES[edge.target[0]]
    source = literal(edge.source[1], where=f"{where}.source.{source_identity}")
    target = literal(edge.target[1], where=f"{where}.target.{target_identity}")
    statement = (
        f"MATCH (a:{edge.source[0]} {{{source_identity}: {source}}}),"
        f" (b:{edge.target[0]} {{{target_identity}: {target}}})"
        f" MERGE (a)-[r:{edge.type}]->(b)"
    )
    assignments = [
        f"r.{name} = {literal(value, where=f'{where}.{name}')}"
        for name, value in sorted(edge.properties.items())
    ]
    if assignments:
        statement += " ON CREATE SET " + ", ".join(assignments)
    return statement


def _compared_counts(
    store: Path,
    expected: dict[str, int],
    *,
    binary: str | Path | None,
    side: str,
) -> dict[str, int]:
    """Read one store's counts and refuse it when they disagree with ``expected``."""
    written = counts(store, binary=binary)
    if written != expected:
        raise BuildError(
            f"{side} at {store} holds {written['nodes']} nodes and"
            f" {written['relationships']} relationships, but the graph has"
            f" {expected['nodes']} nodes and {expected['relationships']} relationships:"
            f" a MATCH in an edge statement found no endpoint, or a node was not written"
        )
    return written


def _excerpt(statement: str, limit: int = 120) -> str:
    """The statement on one line, short enough for an error message."""
    flattened = " ".join(statement.split())
    return flattened if len(flattened) <= limit else flattened[:limit] + "..."
