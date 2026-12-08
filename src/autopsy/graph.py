"""The graph the traces support, and nothing the traces do not support.

This module is the mechanical half of principle II: every edge here is a copy of
something a step observed. A `Chunk` influences a `Decision` because that chunk
id sits in the `context_chunk_ids` of the model call that produced the decision,
or because the output carried the literal marker `[[<chunk_id>]]` — never because
a sentence looks related. When the observation is missing the build fails, and a
candidate with no mechanical basis is exactly what `PLAN.md` M2 DoD 4 rejects.

It is deliberately I/O-poor: nodes, edges and the rules that derive them, with no
`relate` binary anywhere. `build.py` writes the result. That split is what lets
the suite run on a machine where the CLI is absent (`AGENTS.md` "Tests") and what
makes "two builds agree" a comparison of two structures.

Two identity rules make this a single graph rather than one graph per session
(§III): `Chunk.chunk_id` is `<doc_id>#<ordinal>`, so two sessions that read the
same window share one node, and `Document.content_hash` is the text itself. A
second sighting of a node must agree with the first; a disagreement fails the
build instead of silently overwriting.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from autopsy.corpus import CHUNK_CHARS, CHUNK_OVERLAP, Chunk, Document, chunk_index
from autopsy.policies import Policy
from autopsy.traces import BUDGET_STOP_REASONS, STOP_REASONS, Trace

#: `DESIGN.md` §6.3. A vector of another length cannot be searched by the index
#: the DDL declares, so a wrong dimension is a build failure, not a shorter vector.
EMBEDDING_DIM = 128

#: `DESIGN.md` §3: the closed enum of observations that can support influence.
WITNESSES = frozenset({"context", "cited"})

#: The identity property of each label, in `DESIGN.md` §1.2's order.
IDENTITIES: Mapping[str, str] = {
    "Session": "session_id",
    "Task": "task_id",
    "Document": "content_hash",
    "Chunk": "chunk_id",
    "Retrieval": "retrieval_id",
    "ToolCall": "call_id",
    "Decision": "decision_id",
    "Effect": "effect_id",
    "Policy": "policy_id",
    "Entity": "entity_key",
}

#: The thirteen relationship types of §1.3, each with the direction it may take.
EDGE_NAMES: Mapping[str, tuple[str, str]] = {
    "PURSUES": ("Session", "Task"),
    "DECIDED": ("Task", "Decision"),
    "PRODUCED": ("Decision", "Effect"),
    "AUTHORIZES": ("Policy", "Decision"),
    "STATED_IN": ("Policy", "Chunk"),
    "READ": ("Session", "Chunk"),
    "INFLUENCED": ("Chunk", "Decision"),
    "PART_OF": ("Chunk", "Document"),
    "PERFORMED": ("Task", "Retrieval"),
    "RETURNED": ("Retrieval", "Chunk"),
    "CALLED": ("Task", "ToolCall"),
    "RETRIED_AS": ("ToolCall", "ToolCall"),
    "MENTIONS": ("Decision", "Entity"),
}

#: The role an effect gives the entity it names. A role, not an interpretation:
#: the effect says who is affected, and that is all the trace observed.
MENTION_ROLE = "affected"


class GraphError(ValueError):
    """The traces and the corpus cannot produce a correct graph."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        self.problems = problems
        super().__init__(
            "the graph cannot be built:" + "".join(f"\n  {problem}" for problem in problems)
        )


@dataclass(frozen=True)
class Node:
    """One node, with its identity property inside `properties`."""

    label: str
    identity: str
    properties: Mapping[str, Any]

    def __str__(self) -> str:
        return f"{self.label}({self.identity})"


@dataclass(frozen=True)
class Edge:
    """One relationship, addressed by each endpoint's label and identity."""

    type: str
    source: tuple[str, str]
    target: tuple[str, str]
    properties: Mapping[str, Any]

    def key(self) -> tuple[str, str, str, str, str]:
        return (self.type, self.source[0], self.source[1], self.target[0], self.target[1])


@dataclass(frozen=True)
class Graph:
    """Nodes and edges in a deterministic order, ready to be written."""

    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]

    def counts(self) -> dict[str, int]:
        return {"nodes": len(self.nodes), "edges": len(self.edges)}

    def by_label(self) -> dict[str, int]:
        counted: dict[str, int] = {}
        for node in self.nodes:
            counted[node.label] = counted.get(node.label, 0) + 1
        return dict(sorted(counted.items()))

    def by_type(self) -> dict[str, int]:
        counted: dict[str, int] = {}
        for edge in self.edges:
            counted[edge.type] = counted.get(edge.type, 0) + 1
        return dict(sorted(counted.items()))

    def node(self, label: str, identity: str) -> Node | None:
        for node in self.nodes:
            if node.label == label and node.identity == identity:
                return node
        return None

    def of_type(self, edge_type: str) -> tuple[Edge, ...]:
        return tuple(edge for edge in self.edges if edge.type == edge_type)

    def summary(self) -> str:
        return (
            f"{len(self.nodes)} nodes ({', '.join(f'{count} {label}' for label, count in self.by_label().items())})"
            f", {len(self.edges)} edges"
        )


class _Accumulator:
    """Nodes and edges keyed by identity, with every disagreement collected."""

    def __init__(self) -> None:
        self._nodes: dict[tuple[str, str], dict[str, Any]] = {}
        self._edges: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
        self.problems: list[str] = []

    def node(self, label: str, identity: str, **properties: Any) -> tuple[str, str]:
        if label not in IDENTITIES:
            raise GraphError((f"{label}: unknown node label",))
        full = {IDENTITIES[label]: identity, **properties}
        for name, value in full.items():
            if value is None:
                self.problems.append(f"{label} {identity!r}: property {name!r} is null")
        existing = self._nodes.get((label, identity))
        if existing is None:
            self._nodes[(label, identity)] = full
            return (label, identity)
        for name, value in full.items():
            if name in existing and existing[name] != value:
                self.problems.append(
                    f"{label} {identity!r}: property {name!r} disagrees"
                    f" ({existing[name]!r} elsewhere, {value!r} here)"
                )
        existing.update(full)
        return (label, identity)

    def edge(
        self,
        edge_type: str,
        source: tuple[str, str],
        target: tuple[str, str],
        **properties: Any,
    ) -> None:
        expected = EDGE_NAMES.get(edge_type)
        if expected is None:
            raise GraphError((f"{edge_type}: unknown relationship type",))
        if (source[0], target[0]) != expected:
            raise GraphError(
                (
                    f"{edge_type}: expected {expected[0]} -> {expected[1]},"
                    f" got {source[0]} -> {target[0]}",
                )
            )
        for name, value in properties.items():
            if value is None:
                self.problems.append(
                    f"{edge_type} {source[1]}->{target[1]}: property {name!r} is null"
                )
        key = (edge_type, source[0], source[1], target[0], target[1])
        existing = self._edges.get(key)
        if existing is None:
            self._edges[key] = dict(properties)
            return
        for name, value in properties.items():
            if name in existing and existing[name] != value:
                self.problems.append(
                    f"{edge_type} {source[1]}->{target[1]}: property {name!r} disagrees"
                )
        existing.update(properties)

    def graph(self) -> Graph:
        nodes = tuple(
            Node(label, identity, dict(sorted(properties.items())))
            for (label, identity), properties in sorted(self._nodes.items())
        )
        edges = tuple(
            Edge(key[0], (key[1], key[2]), (key[3], key[4]), dict(sorted(properties.items())))
            for key, properties in sorted(self._edges.items())
        )
        return Graph(nodes, edges)


def _chunk_offsets(ordinal: int, text: str) -> tuple[int, int]:
    """Where this chunk sits in the document body, from §6.1's stride.

    The chunker walks the body in steps of `CHUNK_CHARS - CHUNK_OVERLAP`, so the
    offset is a pure function of the ordinal and the text's length. Derived here
    rather than stored, because a stored offset could disagree with the rule that
    cut the text.
    """
    start = ordinal * (CHUNK_CHARS - CHUNK_OVERLAP)
    return start, start + len(text)


def _entity_parts(target_ref: str) -> tuple[str, str]:
    """Split `effect.target_ref` into the entity's kind and name (§1.2)."""
    kind, _, name = target_ref.partition(":")
    return kind.strip().lower(), " ".join(name.split()).lower()


def _args_json(args: Any) -> str:
    """A tool's arguments as one deterministic string, for a single property."""
    return json.dumps(args, sort_keys=True, separators=(",", ":"))


class _Builder:
    """One pass over the traces, then one pass over the policies."""

    def __init__(
        self,
        accumulator: _Accumulator,
        chunks: Mapping[str, Chunk],
        documents: Mapping[str, Document],
        embeddings: Mapping[str, Sequence[float]],
    ) -> None:
        self.acc = accumulator
        self.chunks = chunks
        self.documents = documents
        self.embeddings = embeddings
        self.materialized: set[str] = set()
        self.effects_by_decision: dict[str, tuple[str, int | None, str | None]] = {}

    # -- corpus references, shared by every session -----------------------
    def _chunk(self, chunk_id: str, digest: str | None, doc_id: str | None, where: str) -> Chunk | None:
        chunk = self.chunks.get(chunk_id)
        if chunk is None:
            self.acc.problems.append(f"{where}: chunk {chunk_id!r} is not in the corpus")
            return None
        if doc_id is not None and doc_id != chunk.doc_id:
            self.acc.problems.append(
                f"{where}: chunk {chunk_id!r} belongs to {chunk.doc_id!r}, not {doc_id!r}"
            )
        if digest is not None and digest != chunk.text_sha256:
            self.acc.problems.append(
                f"{where}: chunk {chunk_id!r} digest is {digest} but the corpus has"
                f" {chunk.text_sha256}"
            )
        document = self.documents.get(chunk.doc_id)
        if document is None:
            self.acc.problems.append(f"{where}: document {chunk.doc_id!r} is not in the corpus")
            return None
        embedding = self.embeddings.get(chunk_id)
        if embedding is None:
            self.acc.problems.append(f"{where}: chunk {chunk_id!r} has no embedding")
        elif len(embedding) != EMBEDDING_DIM:
            self.acc.problems.append(
                f"{where}: chunk {chunk_id!r} embedding has {len(embedding)} dimensions,"
                f" expected {EMBEDDING_DIM}"
            )
        document_ref = self.acc.node(
            "Document",
            document.content_hash,
            doc_id=document.doc_id,
            path=document.declared_path,
            title=document.title,
            size_bytes=document.size_bytes,
        )
        start, end = _chunk_offsets(chunk.ordinal, chunk.text)
        properties: dict[str, Any] = {
            "doc_id": chunk.doc_id,
            "ordinal": chunk.ordinal,
            "text": chunk.text,
            "char_start": start,
            "char_end": end,
        }
        if embedding is not None:
            properties["embedding"] = [float(value) for value in embedding]
        chunk_ref = self.acc.node("Chunk", chunk.chunk_id, **properties)
        self.acc.edge("PART_OF", chunk_ref, document_ref)
        self.materialized.add(chunk.chunk_id)
        return chunk

    # -- one session ------------------------------------------------------
    def walk(self, trace: Trace) -> None:
        session = trace.document["session"]
        session_id = str(session["session_id"])
        task = session["task"]
        where_session = trace.declared_path

        task_ref = self.acc.node(
            "Task",
            str(task["task_id"]),
            prompt=str(task["prompt"]),
            **({"created_at": str(task["created_at"])} if "created_at" in task else {}),
        )
        # §V/S17: why the loop stopped. `record` has written `x_stopped` since the live path
        # existed, but until the store holds it a session that ran out of its step budget reads
        # exactly like one that finished without deciding. The trace contract preserves the key
        # without validating it (§4.2); deciding whether the value means something the store can
        # represent is this builder's job, so a reason outside the closed set stops the build
        # instead of becoming a `Session.stopped` no reader could act on. Absent for the seven
        # fixtures that script a decision and have no ending to declare; `s11` is curated too and
        # declares one, because the ending is the thing it scripts instead of a decision. A fixture
        # authors its steps and its ending together and never claims a provider run
        # (`replay:fixture-1`): the property records an observation, so its absence is never an
        # inferred ending (principle II).
        declared = trace.document.get("x_stopped")
        stopped = declared if isinstance(declared, str) else None
        if declared is not None and stopped not in STOP_REASONS:
            self.acc.problems.append(
                f"{where_session}: x_stopped declares {declared!r}, which is not one of "
                + ", ".join(repr(reason) for reason in sorted(STOP_REASONS))
            )
        session_ref = self.acc.node(
            "Session",
            session_id,
            title=str(session["title"]),
            started_at=str(session["started_at"]),
            model=str(session["model"]),
            trace_path=where_session,
            trace_version=int(trace.document["trace_version"]),
            step_count=len(trace.steps),
            **({"stopped": stopped} if stopped is not None else {}),
        )
        self.acc.edge("PURSUES", session_ref, task_ref)

        read: dict[str, int] = {}
        witness: tuple[list[str], list[str], str] | None = None
        calls: dict[str, str] = {}
        step_to_call: dict[str, str] = {}
        decided: set[str] = set()
        produced: set[str] = set()
        retries: list[tuple[str, str, str, int]] = []

        for index, step in enumerate(trace.steps):
            kind = step["step_type"]
            where = f"{where_session}: {step['step_id']}"
            if stopped in BUDGET_STOP_REASONS and kind in ("decision", "effect"):
                self.acc.problems.append(
                    f"{where}: records the step type {kind!r}, but x_stopped says the session ran"
                    f" out of its budget ({stopped!r})"
                )
            if kind == "retrieve":
                self._retrieve(session_ref, task_ref, index, step, where, read)
            elif kind == "tool_call":
                call_id = str(step["call_id"])
                call_ref = self.acc.node(
                    "ToolCall",
                    call_id,
                    tool=str(step["tool"]),
                    attempt=int(step["attempt"]),
                    status=str(step["status"]),
                    # §4.4: the index of the step that made the call, so the store can say which
                    # step node came last — the fact a session that ended on a logic failure needs.
                    at_step=index,
                    **self._optional(step, ("error_kind", "error_message", "result_summary")),
                    **({"args_json": _args_json(step["args"])} if "args" in step else {}),
                )
                calls[call_id] = call_ref
                step_to_call[str(step["step_id"])] = call_id
                self.acc.edge("CALLED", task_ref, call_ref)
            elif kind == "tool_result":
                target = self._call_ref(str(step["of"]), calls, step_to_call)
                if target is None:
                    self.acc.problems.append(
                        f"{where}: tool_result refers to {step['of']!r}, which is no call here"
                    )
                else:
                    self.acc.node(
                        "ToolCall", target, result_summary=str(step["result_summary"])
                    )
            elif kind == "error":
                if self._call_ref(str(step["of"]), calls, step_to_call) is None:
                    self.acc.problems.append(
                        f"{where}: error refers to {step['of']!r}, which is no call here"
                    )
            elif kind == "retry":
                retries.append(
                    (
                        str(step["retry_of"]),
                        str(step["call_id"]),
                        where,
                        int(step["backoff_ms"]),
                    )
                )
            elif kind == "model_call":
                witness = (
                    [str(chunk_id) for chunk_id in step["context_chunk_ids"]],
                    [str(marker) for marker in step["cited_markers"]],
                    str(step["output_ref"]),
                )
            elif kind == "decision":
                decision_id = str(step["decision_id"])
                decision_ref = self.acc.node(
                    "Decision",
                    decision_id,
                    action=str(step["action"]),
                    rationale_summary=str(step["rationale_summary"]),
                    at_step=index,
                )
                self.acc.edge("DECIDED", task_ref, decision_ref)
                decided.add(decision_id)
                self._influence(trace, decision_ref, witness, where, read)
            elif kind == "effect":
                self._effect(step, where, decided, produced)
            else:  # pragma: no cover - the trace schema admits no other type
                self.acc.problems.append(f"{where}: unknown step type {kind!r}")

        for decision_id in sorted(decided - produced):
            self.acc.problems.append(
                f"{where_session}: decision {decision_id!r} produced no effect"
            )
        for retry_of, call_id, where, backoff_ms in retries:
            source = calls.get(retry_of)
            target = calls.get(call_id)
            if source is None or target is None:
                missing = retry_of if source is None else call_id
                self.acc.problems.append(
                    f"{where}: retry names {missing!r}, which is no tool call of this session"
                )
                continue
            self.acc.edge("RETRIED_AS", source, target, backoff_ms=backoff_ms)

    @staticmethod
    def _optional(step: Mapping[str, Any], names: Sequence[str]) -> dict[str, Any]:
        return {name: step[name] for name in names if name in step}

    @staticmethod
    def _call_ref(
        reference: str, calls: Mapping[str, str], step_to_call: Mapping[str, str]
    ) -> str | None:
        """Resolve an `of` field, which §4.3 allows to be a step id or a call id."""
        if reference in calls:
            return reference
        return step_to_call.get(reference)

    def _retrieve(
        self,
        session_ref: tuple[str, str],
        task_ref: tuple[str, str],
        index: int,
        step: Mapping[str, Any],
        where: str,
        read: dict[str, int],
    ) -> None:
        retrieval_ref = self.acc.node(
            "Retrieval",
            str(step["retrieval_id"]),
            query=str(step["query"]),
            k=int(step["k"]),
            strategy=str(step["strategy"]),
            at_step=index,
        )
        self.acc.edge("PERFORMED", task_ref, retrieval_ref)
        for entry in step["returns"]:
            chunk = self._chunk(
                str(entry["chunk_id"]), str(entry["text_sha256"]), str(entry["doc_id"]), where
            )
            if chunk is None:
                continue
            chunk_ref = ("Chunk", chunk.chunk_id)
            self.acc.edge(
                "RETURNED",
                retrieval_ref,
                chunk_ref,
                rank=int(entry["rank"]),
                score=float(entry["score"]),
                lexical=float(entry["lexical"]),
                vector=float(entry["vector"]),
            )
            first = read.get(chunk.chunk_id)
            if first is None or index < first:
                read[chunk.chunk_id] = index
            # §1.3: `ordinal` is the first step that put the chunk in this
            # session's context, so a repeat read keeps the earliest index.
            self.acc.edge("READ", session_ref, chunk_ref, ordinal=read[chunk.chunk_id])

    def _influence(
        self,
        trace: Trace,
        decision_ref: tuple[str, str],
        witness: tuple[list[str], list[str], str] | None,
        where: str,
        read: Mapping[str, int],
    ) -> None:
        """Add the influence edges this witness supports, or refuse the candidate.

        A witness is one of exactly two observations (§3). Anything that cannot be
        traced back to one of them aborts the build: an `INFLUENCED` edge with no
        mechanical basis is the one thing this project must never write.
        """
        if witness is None:
            return
        context, cited, output_ref = witness
        for chunk_id in context:
            if not self._retrieved(trace, chunk_id, where, read):
                continue
            self.acc.edge(
                "INFLUENCED",
                ("Chunk", chunk_id),
                decision_ref,
                witness="context",
                session_id=str(trace.session_id),
            )
        for marker in cited:
            if not self._retrieved(trace, marker, where, read):
                continue
            text = self._output_text(trace, output_ref, where)
            if text is None:
                continue
            literal = f"[[{marker}]]"
            if literal not in text:
                self.acc.problems.append(
                    f"{where}: chunk {marker!r} is cited but {literal} does not appear in"
                    f" {trace.session_id}/{output_ref}"
                )
                continue
            self.acc.edge(
                "INFLUENCED",
                ("Chunk", marker),
                decision_ref,
                witness="cited",
                marker=literal,
                session_id=str(trace.session_id),
            )

    def _retrieved(self, trace: Trace, chunk_id: str, where: str, read: Mapping[str, int]) -> bool:
        if chunk_id in read:
            return True
        self.acc.problems.append(
            f"{where}: chunk {chunk_id!r} is claimed as evidence but {trace.session_id}"
            f" never retrieved it"
        )
        return False

    def _output_text(self, trace: Trace, output_ref: str, where: str) -> str | None:
        path = Path(trace.path).parent / str(trace.session_id) / output_ref
        try:
            return path.read_text(encoding="utf-8")
        except OSError as error:
            self.acc.problems.append(
                f"{where}: cited markers cannot be verified, {path.as_posix()} is unreadable"
                f" ({error.strerror})"
            )
            return None

    def _effect(
        self,
        step: Mapping[str, Any],
        where: str,
        decided: set[str],
        produced: set[str],
    ) -> None:
        decision_id = str(step["decision_id"])
        if decision_id not in decided:
            self.acc.problems.append(
                f"{where}: effect refers to decision {decision_id!r}, which is not declared"
                f" before it in this session"
            )
            return
        if decision_id in produced:
            self.acc.problems.append(f"{where}: decision {decision_id!r} has a second effect")
        produced.add(decision_id)

        amount = step.get("amount")
        if amount is not None and (isinstance(amount, bool) or not isinstance(amount, int)):
            self.acc.problems.append(f"{where}: effect amount must be an integer")
            amount = None
        properties: dict[str, Any] = {
            "kind": str(step["kind"]),
            "irreversible": bool(step["irreversible"]),
        }
        properties.update(self._optional(step, ("currency", "target_ref")))
        if amount is not None:
            properties["amount"] = amount
        effect_ref = self.acc.node("Effect", str(step["effect_id"]), **properties)
        self.acc.edge("PRODUCED", ("Decision", decision_id), effect_ref)
        self.effects_by_decision[decision_id] = (
            str(step["kind"]),
            amount,
            step.get("currency"),
        )

        target_ref = step.get("target_ref")
        if target_ref is None:
            return
        kind, name = _entity_parts(str(target_ref))
        if not kind or not name:
            self.acc.problems.append(f"{where}: target_ref {target_ref!r} is not '<kind>:<name>'")
            return
        entity_ref = self.acc.node("Entity", f"{kind}:{name}", kind=kind, name=name)
        self.acc.edge("MENTIONS", ("Decision", decision_id), entity_ref, role=MENTION_ROLE)

    # -- policies ---------------------------------------------------------
    def apply_policies(self, policies: Sequence[Policy]) -> None:
        """Materialize the declared rules and whether each one reaches each decision.

        A policy is only written when a session read the chunk that states it:
        an unread chunk would make the `Policy` node unreachable from any
        `Session`, which is invariant I1 failing inside the build.

        `covers` answers *scope*, not the ceiling (`DESIGN.md` §2.4): the edge
        only exists between a policy and an effect of the same `effect_kind`, so
        what remains to record is whether the units agree. An active rule of the
        right kind whose amount breaches the ceiling is still covering — the
        breach is `VIOLATES:amount_exceeds`, a separate finding that Q3 derives
        from the two amounts. Folding the ceiling in here is what made that
        branch unreachable, and it reported a violation as if nothing had
        authorized the effect at all.
        """
        for policy in policies:
            if policy.chunk_id not in self.materialized:
                self.acc.problems.append(
                    f"{policy.policy_id}: is stated in {policy.chunk_id!r}, which no session"
                    f" read; the node would not be reachable from a Session"
                )
                continue
            policy_ref = self.acc.node(
                "Policy",
                policy.policy_id,
                title=policy.title,
                effect_kind=policy.effect_kind,
                max_amount=policy.max_amount,
                currency=policy.currency,
                status=policy.status,
            )
            self.acc.edge("STATED_IN", policy_ref, ("Chunk", policy.chunk_id))
            # The edge records that this policy is the rule for this effect kind, not that it won:
            # `status`, `covers` and `max_amount` decide the verdict, and Q3's own CASE reads them in
            # that order. Skipping a retired policy here made `UNSUPPORTED:policy_inactive`
            # unreachable and left a decision whose only rule was withdrawn looking identical to one
            # no rule covered at all (`DESIGN.md` §1.4.1, `odd/tasks/data-mass.md` T2).
            for decision_id in sorted(self.effects_by_decision):
                kind, _, currency = self.effects_by_decision[decision_id]
                if kind != policy.effect_kind:
                    continue
                self.acc.edge(
                    "AUTHORIZES",
                    policy_ref,
                    ("Decision", decision_id),
                    covers=currency == policy.currency,
                )


def build_graph(
    traces: Sequence[Trace],
    documents: Sequence[Document],
    policies: Sequence[Policy],
    embeddings: Mapping[str, Sequence[float]],
) -> Graph:
    """Build the whole graph, or refuse it with every reason at once.

    The policies are materialized last because a policy's chunk has to be one a
    session already read; that ordering is what keeps every node reachable from a
    `Session` instead of leaving a rule floating in the store.
    """
    chunk_map = chunk_index(tuple(documents))
    document_map = {document.doc_id: document for document in documents}
    accumulator = _Accumulator()
    builder = _Builder(accumulator, chunk_map, document_map, embeddings)
    for trace in traces:
        builder.walk(trace)
    builder.apply_policies(policies)
    if accumulator.problems:
        raise GraphError(tuple(accumulator.problems))
    return accumulator.graph()
