"""The `trace_version` contract: a trace is validated before anything reads it.

`DESIGN.md` §4.2 fixes the shape and the enforcement: strict rejection of any
key the contract does not name, the offending path in the message, and a
version check that fails by name. The reason this module exists before the
graph builder (PLAN §6 R10) is that a schema drift discovered after the traces
are curated and committed is a rewrite; a drift discovered here is a message.

Two rules shape the design:

- **Every problem is collected, not the first one.** A curation cycle that
  costs one round trip per defect is a cycle nobody runs twice.
- **The loader knows no graph.** It answers "is this document well formed and
  self-consistent?", never "what does it mean in the store". That belongs to
  the builder (M2), so the two can be tested apart.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from autopsy import paths
from autopsy.sanitize import scrub

#: The only accepted version. A bump is its own commit (R10), never a quiet
#: extra case in a branch.
TRACE_VERSION = 2
SUPPORTED_VERSIONS = frozenset({TRACE_VERSION})

STEP_TYPES = frozenset(
    {"retrieve", "tool_call", "tool_result", "model_call", "decision", "effect", "error", "retry"}
)

#: §4.4 and §V: the closed set has two classes, and the class of a kind is what decides whether a
#: retry is even representable. A transient failure is retryable with backoff (`s3`); a logic
#: failure is never retried and ends the session (`s4`). Widening a value set is not a field
#: change, so `trace_version` stays 2 (§4.4).
TRANSIENT_ERROR_KINDS = frozenset({"timeout", "rate_limit", "network", "provider_error"})
LOGIC_ERROR_KINDS = frozenset({"invalid_tool", "malformed_step", "impossible_state"})
ERROR_KINDS = TRANSIENT_ERROR_KINDS | LOGIC_ERROR_KINDS

#: Why a run stopped, one name each. The vocabulary lives here because `x_stopped` — the
#: producer's own record of the ending (`record.py`) — is validated against it below, and a closed
#: set a trace is checked with is part of the contract, not of the loop that happens to fill it
#: (agent.py imports these names). Closed on purpose: a new reason is a decision about what the
#: record says, so it is named here and never spelled inline at a call site.
STOP_FINISHED = "finished"
STOP_MAX_STEPS = "max_steps"
STOP_MAX_TOKENS = "max_tokens"
STOP_LOGIC_FAILURE = "logic_failure"
STOP_TRANSIENT_FAILURE_EXHAUSTED = "transient_failure_exhausted"
STOP_TOOL_FAILURE = "tool_failure"

STOP_REASONS = frozenset(
    {
        STOP_FINISHED,
        STOP_MAX_STEPS,
        STOP_MAX_TOKENS,
        STOP_LOGIC_FAILURE,
        STOP_TRANSIENT_FAILURE_EXHAUSTED,
        STOP_TOOL_FAILURE,
    }
)

#: The reasons that mean the loop ended because it ran out of room, not because it was done. They
#: share one consequence: a session that ended this way was still trying to reach a decision, so a
#: trace that declares one and records a decision or an effect says two things about one session.
BUDGET_STOP_REASONS = frozenset({STOP_MAX_STEPS, STOP_MAX_TOKENS})

ERROR_MESSAGE_LIMIT = 200

STEP_ID_PATTERN = re.compile(r"^s[0-9]+-[0-9]{2,}$")

#: Keys under this prefix are a producer's own diagnostics: preserved, never
#: validated, so a note can be added without a version bump (§4.2).
EXTENSION_PREFIX = "x_"

#: Steps declare their own fields; these are shared by all of them.
_COMMON_STEP_FIELDS = frozenset({"step_id", "step_type", "at"})

_STEP_FIELDS: dict[str, frozenset[str]] = {
    "retrieve": frozenset({"retrieval_id", "query", "k", "strategy", "returns"}),
    "tool_call": frozenset(
        {
            "call_id",
            "tool",
            "attempt",
            "status",
            "args",
            "result_summary",
            "error_kind",
            "error_message",
        }
    ),
    "tool_result": frozenset({"of", "result_summary"}),
    "model_call": frozenset({"turn", "context_chunk_ids", "cited_markers", "output_ref"}),
    "decision": frozenset({"decision_id", "action", "rationale_summary"}),
    "effect": frozenset(
        {"decision_id", "effect_id", "kind", "amount", "currency", "target_ref", "irreversible"}
    ),
    "error": frozenset({"of", "error_kind", "error_message"}),
    "retry": frozenset({"retry_of", "call_id", "attempt", "backoff_ms"}),
}

_STEP_REQUIRED: dict[str, tuple[str, ...]] = {
    "retrieve": ("retrieval_id", "query", "k", "strategy", "returns"),
    "tool_call": ("call_id", "tool", "attempt", "status"),
    "tool_result": ("of", "result_summary"),
    "model_call": ("turn", "context_chunk_ids", "cited_markers", "output_ref"),
    "decision": ("decision_id", "action", "rationale_summary"),
    "effect": ("decision_id", "effect_id", "kind", "irreversible"),
    "error": ("of", "error_kind", "error_message"),
    "retry": ("retry_of", "call_id", "attempt", "backoff_ms"),
}

#: (allowed, required, type per field) for the fixed-shape objects.
_SCHEMA: dict[str, tuple[frozenset[str], tuple[str, ...], dict[str, str]]] = {
    "": (
        frozenset({"trace_version", "sanitizer", "session", "steps"}),
        ("trace_version", "sanitizer", "session", "steps"),
        {"trace_version": "integer", "sanitizer": "object", "session": "object", "steps": "list"},
    ),
    "sanitizer": (
        frozenset({"version", "sanitized"}),
        ("version", "sanitized"),
        {"version": "integer", "sanitized": "boolean"},
    ),
    "session": (
        frozenset({"session_id", "title", "started_at", "model", "trace_path", "task"}),
        ("session_id", "title", "started_at", "model", "trace_path", "task"),
        {
            "session_id": "string",
            "title": "string",
            "started_at": "string",
            "model": "string",
            "trace_path": "string",
            "task": "object",
        },
    ),
    "session.task": (
        frozenset({"task_id", "prompt", "created_at"}),
        ("task_id", "prompt"),
        {"task_id": "string", "prompt": "string", "created_at": "string"},
    ),
    "returns[]": (
        frozenset({"chunk_id", "doc_id", "text_sha256", "rank", "score", "lexical", "vector"}),
        ("chunk_id", "doc_id", "text_sha256", "rank", "score", "lexical", "vector"),
        {
            "chunk_id": "string",
            "doc_id": "string",
            "text_sha256": "string",
            "rank": "integer",
            "score": "number",
            "lexical": "number",
            "vector": "number",
        },
    ),
}


class TraceError(ValueError):
    """A trace is missing, unreadable, or violates the `trace_version` contract.

    ``problems`` is the full list the loader found, each formatted as
    ``location: message``, because the location is what makes the message
    actionable (§4.2).
    """

    def __init__(
        self, origin: str | Path, entries: Sequence[tuple[str, str]], headline: str | None = None
    ) -> None:
        self.origin = str(origin)
        self.entries = tuple(entries)
        self.problems = tuple(
            f"{location}: {message}" if location else message for location, message in self.entries
        )
        if headline is None and len(self.entries) == 1:
            location, message = self.entries[0]
            headline = f"{location}: {message}" if location else message
        if headline is not None:
            super().__init__(f"{self.origin}: {headline}")
        else:
            lines = [f"{self.origin}: {len(self.entries)} problems"]
            lines.extend(f"  {problem}" for problem in self.problems)
            super().__init__("\n".join(lines))


@dataclass(frozen=True)
class Trace:
    """One validated trace, with its parsed document intact."""

    path: Path
    document: Mapping[str, Any]

    @property
    def session_id(self) -> str:
        return str(self.document["session"]["session_id"])

    @property
    def declared_path(self) -> str:
        """Where the trace says it lives: the value the store records (OW20)."""
        return str(self.document["session"]["trace_path"])

    @property
    def steps(self) -> tuple[Mapping[str, Any], ...]:
        return tuple(self.document["steps"])


def _type_of(value: Any) -> str:
    """The value's type as the error messages spell it."""
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    return type(value).__name__


def _matches(value: Any, expected: str) -> bool:
    """True when ``value`` satisfies the declared field type."""
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "string":
        return isinstance(value, str)
    if expected == "list":
        return isinstance(value, list)
    if expected == "object":
        return isinstance(value, dict)
    raise AssertionError(f"undeclared field type {expected!r}")


class _Report:
    """Accumulates problems so one run reports all of them."""

    def __init__(self) -> None:
        self.entries: list[tuple[str, str]] = []

    def add(self, location: str, message: str) -> None:
        self.entries.append((location, message))

    def fields(
        self,
        node: Any,
        path: str,
        allowed: frozenset[str],
        required: Sequence[str],
        types: Mapping[str, str],
    ) -> None:
        """Check one object against its declared fields, recursing into none."""
        if not isinstance(node, dict):
            self.add(path or "<root>", f"expected object, found {_type_of(node)}")
            return
        for name in node:
            if name.startswith(EXTENSION_PREFIX):
                continue
            if name not in allowed:
                self.add(_join(path, name), "unknown field")
        for name in required:
            if name not in node:
                self.add(_join(path, name), "missing field")
        for name, kind in types.items():
            if name in node and not _matches(node[name], kind):
                self.add(_join(path, name), f"expected {kind}, found {_type_of(node[name])}")


def _join(path: str, name: str) -> str:
    """Build the dotted path the messages and the design both use."""
    return f"{path}.{name}" if path else name


def _kind_list(kinds: frozenset[str]) -> str:
    """Render one class of error kinds the way the rejection message lists it."""
    return ", ".join(repr(value) for value in sorted(kinds))


def _literal(value: Any) -> str:
    """Render a rejected value the way the message reads it: no Python quotes."""
    if isinstance(value, str):
        return value
    return json.dumps(value)


def _index(path: str, position: int) -> str:
    """Build the bracketed path of a list element."""
    return f"{path}[{position}]"


def _validate_document(document: Any, report: _Report) -> None:
    """Check the whole document, structure first and references second."""
    allowed, required, types = _SCHEMA[""]
    report.fields(document, "", allowed, required, types)
    if not isinstance(document, dict):
        return

    for name in ("sanitizer", "session"):
        if isinstance(document.get(name), dict):
            node_allowed, node_required, node_types = _SCHEMA[name]
            report.fields(document[name], name, node_allowed, node_required, node_types)

    task = document.get("session", {}).get("task") if isinstance(document.get("session"), dict) else None
    if isinstance(task, dict):
        task_allowed, task_required, task_types = _SCHEMA["session.task"]
        report.fields(task, "session.task", task_allowed, task_required, task_types)

    if isinstance(document.get("sanitizer"), dict) and document["sanitizer"].get("sanitized") is False:
        report.add("sanitizer.sanitized", "the trace was not sanitized")

    steps = document.get("steps")
    if isinstance(steps, list):
        _validate_steps(steps, report)

    _check_declared_stop(document, report)


def _validate_steps(steps: list[Any], report: _Report) -> None:
    seen: set[str] = set()
    previous_at: datetime | None = None

    for position, step in enumerate(steps):
        path = _index("steps", position)
        if not isinstance(step, dict):
            report.add(path, f"expected object, found {_type_of(step)}")
            continue

        step_type = step.get("step_type")
        if "step_type" in step and step_type not in STEP_TYPES:
            report.add(_join(path, "step_type"), f"unknown step type {step_type!r}")
            continue

        fields = _STEP_FIELDS.get(step_type, frozenset())
        required = _STEP_REQUIRED.get(step_type, ("step_id", "step_type", "at"))
        report.fields(step, path, _COMMON_STEP_FIELDS | fields, required, {})
        _check_step_scalars(step, path, report)

        step_id = step.get("step_id")
        if isinstance(step_id, str):
            if not STEP_ID_PATTERN.match(step_id):
                report.add(_join(path, "step_id"), "does not match ^s[0-9]+-[0-9]{2,}$")
            elif step_id in seen:
                report.add(_join(path, "step_id"), f"duplicate step_id {step_id!r}")
            else:
                seen.add(step_id)

        previous_at = _check_timestamp(step, path, previous_at, report)
        _check_step_shape(step, path, report)
        _check_returns(step, path, report)

    _check_references(steps, report)


def _check_declared_stop(document: Mapping[str, Any], report: _Report) -> None:
    """Check `x_stopped`, the producer's own record of why the loop ended.

    The key is a producer extension (§4.2), so the schema preserves it without validating it — and
    a diagnostic nobody checks is a comment, not evidence. Two rules make it one: its value is a
    member of the closed set the loop returns, and a session that ran out of its budget cannot also
    have decided or acted, because a decision is what that loop was still trying to reach. Both
    budget-shaped reasons carry that consequence, which is why the rule reads
    :data:`BUDGET_STOP_REASONS` and not one member of it.

    Silence stays legal. A curated fixture ran no loop, so it has no ending to observe, and
    declaring one for it would author an observation rather than record it (principle II).
    """
    if "x_stopped" not in document:
        return
    stopped = document["x_stopped"]
    if not isinstance(stopped, str) or stopped not in STOP_REASONS:
        report.add("x_stopped", "not one of " + _kind_list(STOP_REASONS))
        return
    if stopped not in BUDGET_STOP_REASONS:
        return
    steps = document.get("steps")
    if not isinstance(steps, list):
        return
    for position, step in enumerate(steps):
        if not isinstance(step, dict):
            continue
        kind = step.get("step_type")
        if kind in ("decision", "effect"):
            report.add(
                _index("steps", position),
                f"records the step type {kind!r}, but x_stopped says the session ran out of its"
                f" budget ({stopped!r})",
            )


def _check_step_scalars(step: Mapping[str, Any], path: str, report: _Report) -> None:
    """Check the per-type fields whose rule is 'a value of this type'."""
    for name, kind in (
        ("query", "string"),
        ("strategy", "string"),
        ("tool", "string"),
        ("status", "string"),
        ("action", "string"),
        ("rationale_summary", "string"),
        ("kind", "string"),
        ("currency", "string"),
    ):
        if name in step and not _matches(step[name], kind):
            report.add(_join(path, name), f"expected {kind}, found {_type_of(step[name])}")
    for name in ("k", "attempt", "turn", "rank", "backoff_ms", "amount"):
        if name in step and not _matches(step[name], "integer"):
            report.add(_join(path, name), f"expected integer, found {_type_of(step[name])}")


def _check_timestamp(
    step: Mapping[str, Any], path: str, previous: datetime | None, report: _Report
) -> datetime | None:
    """Check ``at`` is an ISO-8601 instant and never earlier than its predecessor."""
    value = step.get("at")
    if not isinstance(value, str):
        return previous
    moment = _parse_instant(value)
    if moment is None:
        report.add(_join(path, "at"), "not an ISO-8601 timestamp")
        return previous
    if previous is not None and moment < previous:
        report.add(_join(path, "at"), f"earlier than {_previous_at_path(path)}.at")
        return moment
    return moment


def _previous_at_path(path: str) -> str:
    """The step path preceding ``path``, for the ordering message."""
    position = int(path.rsplit("[", 1)[1].rstrip("]"))
    return _index("steps", position - 1)


def _parse_instant(value: str) -> datetime | None:
    """Parse an ISO-8601 timestamp that carries both a date and a time."""
    if "T" not in value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _check_step_shape(step: Mapping[str, Any], path: str, report: _Report) -> None:
    """Check the rules that depend on one field's value, per step type."""
    step_type = step.get("step_type")

    if step_type == "tool_call":
        status = step.get("status")
        if status == "error":
            for name in ("error_kind", "error_message"):
                if name not in step:
                    report.add(_join(path, name), "required when status is 'error'")
        elif status == "ok":
            for name in ("error_kind", "error_message"):
                if name in step:
                    report.add(_join(path, name), "not allowed when status is 'ok'")
            if "args" not in step:
                report.add(_join(path, "args"), "required when status is 'ok'")
        elif "status" in step and status != "ok":
            report.add(_join(path, "status"), f"unknown status {status!r}")

    if "error_kind" in step:
        kind = step["error_kind"]
        if kind not in ERROR_KINDS:
            # The message names the two classes, because which class a kind belongs to is the
            # difference between an attempt that may be retried and a session that has ended.
            report.add(
                _join(path, "error_kind"),
                "not one of "
                + _kind_list(TRANSIENT_ERROR_KINDS)
                + " (transient, retried with backoff) or "
                + _kind_list(LOGIC_ERROR_KINDS)
                + " (logic, aborts the session)",
            )
    if "error_message" in step and isinstance(step["error_message"], str):
        if len(step["error_message"]) > ERROR_MESSAGE_LIMIT:
            report.add(_join(path, "error_message"), f"longer than {ERROR_MESSAGE_LIMIT} characters")

    if step_type == "effect":
        if "amount" in step and "currency" not in step:
            report.add(_join(path, "currency"), "required when amount is present")
        if "irreversible" in step and not isinstance(step["irreversible"], bool):
            report.add(_join(path, "irreversible"), "expected boolean, found " + _type_of(step["irreversible"]))

    for name in ("context_chunk_ids", "cited_markers"):
        if name in step and not isinstance(step[name], list):
            report.add(_join(path, name), f"expected list, found {_type_of(step[name])}")


def _check_returns(step: Mapping[str, Any], path: str, report: _Report) -> None:
    """Check every ``returns[]`` element against its own declared shape."""
    returns = step.get("returns")
    if not isinstance(returns, list):
        return
    allowed, required, types = _SCHEMA["returns[]"]
    ranks: set[int] = set()
    for position, entry in enumerate(returns):
        entry_path = _index(_join(path, "returns"), position)
        report.fields(entry, entry_path, allowed, required, types)
        if not isinstance(entry, dict):
            continue
        rank = entry.get("rank")
        if isinstance(rank, int) and not isinstance(rank, bool):
            if rank in ranks:
                report.add(_join(entry_path, "rank"), f"duplicate rank {rank}")
            ranks.add(rank)


def _check_references(steps: Iterable[Any], report: _Report) -> None:
    """Check every id that points at another step actually lands somewhere."""
    step_list = [step for step in steps if isinstance(step, dict)]
    step_ids = {step.get("step_id") for step in step_list}
    call_ids = {
        step.get("call_id")
        for step in step_list
        if step.get("step_type") == "tool_call" and isinstance(step.get("call_id"), str)
    }
    failed_calls = {
        step.get("call_id"): step.get("attempt")
        for step in step_list
        if step.get("step_type") == "tool_call"
        and step.get("status") == "error"
        and isinstance(step.get("call_id"), str)
    }
    decision_ids = {
        step.get("decision_id")
        for step in step_list
        if step.get("step_type") == "decision" and isinstance(step.get("decision_id"), str)
    }
    step_to_call = {
        step.get("step_id"): step.get("call_id")
        for step in step_list
        if step.get("step_type") == "tool_call" and isinstance(step.get("call_id"), str)
    }
    logic_calls = {
        step.get("call_id")
        for step in step_list
        if step.get("step_type") == "tool_call"
        and step.get("status") == "error"
        and step.get("error_kind") in LOGIC_ERROR_KINDS
    }

    for step in step_list:
        path = _step_path(step, step_list)
        step_type = step.get("step_type")

        if step_type in {"error", "tool_result"}:
            target = step.get("of")
            if isinstance(target, str) and target not in step_ids and target not in call_ids:
                report.add(_join(path, "of"), f"no step or call named {target!r}")

        if step_type == "retry":
            new_call = step.get("call_id")
            if isinstance(new_call, str) and new_call not in call_ids:
                report.add(_join(path, "call_id"), f"no tool_call named {new_call!r}")

            target = step.get("retry_of")
            if isinstance(target, str):
                if target in logic_calls:
                    # §V: a logic failure is recorded and aborts, never retried into agreement.
                    report.add(
                        _join(path, "retry_of"),
                        f"{target!r} failed for a logic reason, which is never retried",
                    )
                elif target in call_ids and target not in failed_calls:
                    report.add(_join(path, "retry_of"), f"{target!r} is not a failed call")
                elif target not in call_ids:
                    report.add(_join(path, "retry_of"), f"no step or call named {target!r}")
                elif isinstance(step.get("attempt"), int) and not isinstance(
                    step.get("attempt"), bool
                ):
                    expected = int(failed_calls[target]) + 1
                    if step["attempt"] != expected:
                        report.add(
                            _join(path, "attempt"),
                            f"expected {expected}, the retry of attempt {failed_calls[target]}",
                        )

        if step_type == "effect":
            target = step.get("decision_id")
            if isinstance(target, str) and target not in decision_ids:
                report.add(_join(path, "decision_id"), f"no decision named {target!r}")

    _check_abort_ends_the_session(step_list, step_to_call, logic_calls, report)


def _check_abort_ends_the_session(
    step_list: Sequence[Mapping[str, Any]],
    step_to_call: Mapping[str, Any],
    logic_calls: set[Any],
    report: _Report,
) -> None:
    """§V: a logic failure ends the session, so the trace may not continue past it.

    The abort is recorded on the failed call, on the `error` step that restates it, or on both, and
    the only step either shape may be followed by is that one restating `error` step: everything
    between the call and it, and everything after it, is the continuation §V refuses. Only the
    first is reported, because the defect is one continuation and deleting it is one edit.
    """
    for position, step in enumerate(step_list):
        step_type = step.get("step_type")
        record = position
        if step_type == "tool_call" and step.get("call_id") in logic_calls:
            restated = _restating_error(step_list, position, step.get("call_id"), step_to_call)
            if restated == position + 1:
                # The restating error step is the last position this abort allows.
                record = restated
        elif step_type != "error" or step.get("error_kind") not in LOGIC_ERROR_KINDS:
            continue
        if record + 1 < len(step_list):
            report.add(
                _index("steps", record + 1),
                f"comes after steps[{record}], the record of a logic failure,"
                " which ends the session",
            )
        return


def _restating_error(
    step_list: Sequence[Mapping[str, Any]],
    position: int,
    call_id: Any,
    step_to_call: Mapping[str, Any],
) -> int | None:
    """The position of the `error` step that restates the failed call, when one follows it.

    `of` may name the call itself or the step that made it, so both spellings resolve here. A call
    with no such step is its own record, and the abort is then terminal on the call alone.
    """
    for later in range(position + 1, len(step_list)):
        candidate = step_list[later]
        if candidate.get("step_type") != "error":
            continue
        named = candidate.get("of")
        if named == call_id or step_to_call.get(named) == call_id:
            return later
    return None


def _step_path(step: Mapping[str, Any], steps: Sequence[Mapping[str, Any]]) -> str:
    """The ``steps[i]`` path of one step inside its own document."""
    for position, candidate in enumerate(steps):
        if candidate is step:
            return _index("steps", position)
    raise AssertionError("step not found in its own document")


def _declared_path_problems(
    document: Mapping[str, Any], reached: Path
) -> tuple[tuple[str, str], ...]:
    """The ``session.trace_path`` claims this file cannot corroborate (§2.1, OW20).

    A missing or mistyped field is the schema's problem and is reported there; this adds the two
    claims the schema cannot check on its own: a spelling no tree could satisfy, and a path that
    is not where the loader found the file.
    """
    session = document.get("session")
    declared = session.get("trace_path") if isinstance(session, dict) else None
    if not isinstance(declared, str):
        # The schema reports a missing or mistyped field; anything else is this rule's job, and an
        # empty string is a declaration that names nothing, not an absent one.
        return ()
    problem = paths.shape_problem(declared) or paths.match_problem(declared, reached)
    return () if problem is None else (("session.trace_path", problem),)


def load_trace(path: str | Path) -> Trace:
    """Read, parse and validate one trace file.

    Raises :class:`TraceError` with every problem found. The version is checked
    first and alone: an unsupported version makes the rest of the contract
    meaningless, so reporting field problems against a schema the file was not
    written for would only mislead.
    """
    trace_path = Path(path)
    try:
        raw = trace_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise TraceError(trace_path, [("", f"cannot read the file: {exc}")]) from exc
    try:
        document = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TraceError(trace_path, [("JSON", str(exc))]) from exc

    if not isinstance(document, dict):
        raise TraceError(trace_path, [("", f"expected a JSON object, found {_type_of(document)}")])

    version = document.get("trace_version")
    if version not in SUPPORTED_VERSIONS:
        headline = f"unsupported trace_version: {_literal(version)}"
        raise TraceError(
            trace_path, [("trace_version", headline)], headline=headline
        )

    report = _Report()
    _validate_document(document, report)
    report.entries.extend(_declared_path_problems(document, trace_path))
    if report.entries:
        raise TraceError(trace_path, report.entries)

    # §4.5 is enforced on read as well as on write: a trace that reached disk
    # by another route still cannot carry a credential value or a datum into
    # the store. The sanitizer has the last word, and it reports every finding.
    return Trace(path=trace_path, document=scrub(document))


def load_traces(directory: str | Path) -> tuple[Trace, ...]:
    """Load every ``*.json`` under ``directory`` in path order.

    Path order is part of the contract, not a convenience: two builds of the
    same traces must produce the same store (PLAN §6 R2), and filesystem order
    is not stable. An empty directory is an error rather than an empty result,
    because a store built from nothing looks exactly like a successful build.
    """
    root = Path(directory)
    if not root.is_dir():
        raise TraceError(root, [("", "no trace files: the directory does not exist")])
    paths = sorted(root.glob("*.json"))
    if not paths:
        raise TraceError(root, [("", "no trace files found (expected s1.json, s2.json, s3.json)")])

    traces = [load_trace(path) for path in paths]
    seen: dict[str, Path] = {}
    duplicates: list[tuple[str, str]] = []
    for trace in traces:
        first = seen.setdefault(trace.session_id, trace.path)
        if first is not trace.path:
            duplicates.append(
                (
                    "",
                    f"duplicate session_id {trace.session_id!r} in {first.name} and {trace.path.name}",
                )
            )
    if duplicates:
        raise TraceError(root, duplicates)
    return tuple(traces)
