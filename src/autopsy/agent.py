"""The owned agent loop of ``CONSTITUTION.md`` §3: one seam, and the caps that bound a run.

Why the loop lives here instead of inside a provider client: this module is the unit that owns the
budget, the failure classification and the recording. A backend that retried inside itself would make
§V unobservable — the record must show the failed call, its error and the retry — and a backend that
owned the loop could spend past a cap the repository promised.

Three things this module deliberately does not do:

* It does not build the trace document. ``traces.py`` owns that contract, and the T2 unit of
  ``odd/tasks/m7-live-path.md`` owns the mapping from these steps to its step types. The loop only
  gives each step a local reference, so a later step can name an earlier one without inventing a
  ``step_id`` that belongs to the document.
* It does not retry a logic failure, and never retries past ``Caps.max_retries``. Both are what §V
  asks for, so they live here and not in a backend that could be swapped for one with other habits.
* It does not pick a step id or a timestamp. A step counted here is a step the trace will carry, so
  ``Caps.max_steps`` is measured against what ``Session.step_count`` will report: a cap of twelve
  cannot end with a fifteen-row trace. That holds inside the retry loop too, because every append
  goes through :func:`_record`: an attempt, its error and its retry are three steps of the *same*
  budget, so a storm of transient failures stops at the cap instead of counting past it, and a
  refused step ends the run before another backend call is made. The retry step is stricter than a
  plain append, because it announces a call that has not been made yet: it is recorded only when the
  attempt it names has room too, so a returned :class:`RunResult` never carries a ``retry`` whose
  ``call_id`` no later ``model_call`` holds. And the delay a retry announces is a delay that
  *elapses*: the loop waits on the injected ``sleep`` between recording the retry and making the
  call, so ``backoff_ms`` describes what happened instead of a number nobody waited.

A tool that cannot run is a failure like any other and never an exception escaping :func:`run`. It is
recorded twice — the failed ``tool_call`` with ``status`` ``error``, then the ``error`` step naming
that call — and the run stops: a :class:`LogicFailure` (an invalid tool is one) ends it as
``logic_failure``, a :class:`TransientFailure` as ``tool_failure``. Tool arguments the wire cannot
encode are the same kind of failure: ``json.dumps`` raises ``TypeError`` for a value it cannot
represent, so that call is recorded as an ``error`` step with ``malformed_step`` naming the call that
asked for it, and the run ends as ``logic_failure``; a ``TypeError`` escaping :func:`run` would leave
the record with no step and no stop reason, which is the one outcome §V's ``malformed_step`` exists
to prevent. Tool retries are not implemented in this unit, so a transient tool failure ends the run
on its first attempt: calling that an exhausted retry budget would report a retry that never ran
(§V). Only :class:`BackendFailure` is caught there: any other exception is a programming error, and
swallowing it would hide a defect behind a clean-looking trace.

The conversation crosses the seam the way ``CONSTITUTION.md`` §3 names it — ``next_step(messages,
tools)`` — so a backend sees the tool surface and every tool result the model asked for, and needs no
side channel. The history is a list of plain dicts in OpenAI chat-completions shape, the one wire
format the closed provider table speaks; the model's own text rides on the ``model_call`` step
because trace assembly cannot recover what it never received.
"""

from __future__ import annotations

import copy
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Mapping, Protocol, Sequence

from autopsy.traces import ERROR_KINDS, ERROR_MESSAGE_LIMIT, LOGIC_ERROR_KINDS, TRANSIENT_ERROR_KINDS

#: The members of :data:`STOP_REASONS`, one name each. :func:`run` returns these and never a bare
#: literal, so renaming one is a single edit and a typo is a ``ValueError`` from
#: :class:`RunResult` instead of a record a reader has to interpret (S17, advisory
#: ``R3-stop-reasons-unused``).
STOP_FINISHED = "finished"
STOP_MAX_STEPS = "max_steps"
STOP_MAX_TOKENS = "max_tokens"
STOP_LOGIC_FAILURE = "logic_failure"
STOP_TRANSIENT_FAILURE_EXHAUSTED = "transient_failure_exhausted"
STOP_TOOL_FAILURE = "tool_failure"

#: Why a run stopped. Closed on purpose: a new reason is a decision about what the record says, so it
#: is named here and not spelled inline at a call site.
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

#: The default backoff pattern, in milliseconds. Two retries, the same shape `s3` records.
DEFAULT_BACKOFF_MS = (1000, 4000)


def _instant() -> str:
    """The moment a step is appended, in the UTC ISO-8601 shape a trace requires (S22).

    The loop is the only stage that knows when a step happened: the steps are only dicts by the
    time assembly sees them, so a timestamp it could add would be the assembly\'s clock wearing the
    step\'s name. Seconds are enough because `traces.py` only requires non-decreasing instants.
    """
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class Caps:
    """The hard ceiling of one run, in steps and in tokens (§2 VI).

    Both are required. There is no unlimited value and no default budget: a run without a ceiling
    spends somebody's real money, so the caller has to state the ceiling it means.
    """

    max_steps: int
    max_tokens: int
    max_retries: int = 2
    backoff_ms: Sequence[int] = DEFAULT_BACKOFF_MS

    def __post_init__(self) -> None:
        if self.max_steps < 1:
            raise ValueError(f"max_steps must be at least 1, got {self.max_steps}")
        if self.max_tokens < 1:
            raise ValueError(f"max_tokens must be at least 1, got {self.max_tokens}")
        if self.max_retries < 0:
            raise ValueError(f"max_retries cannot be negative, got {self.max_retries}")
        if not self.backoff_ms:
            raise ValueError("backoff_ms needs at least one delay")

    def backoff_for(self, retry: int) -> int:
        """The delay before the given retry, 1-based, clamped to the pattern's last entry."""
        index = min(retry - 1, len(self.backoff_ms) - 1)
        return int(self.backoff_ms[index])


@dataclass(frozen=True)
class Turn:
    """One request for a model reply: what is left of the budget, and the conversation so far.

    ``messages`` and ``tools`` are what ``CONSTITUTION.md`` §3 names in ``next_step(messages,
    tools)``. They default to empty so a turn that carries neither still describes a run.
    """

    number: int
    max_tokens: int
    messages: tuple[Mapping[str, object], ...] = ()
    tools: tuple[Mapping[str, object], ...] = ()


@dataclass(frozen=True)
class ToolRequest:
    """A tool the model asked the loop to run."""

    call_id: str
    tool: str
    arguments: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Reply:
    """One model answer: its text, the tokens it reports, and the tools it asked for."""

    text: str = ""
    usage: int = 0
    tool_requests: tuple[ToolRequest, ...] = ()


@dataclass(frozen=True)
class Step:
    """One recorded step, identified locally so a later step can name it.

    ``fields`` carries the step's own vocabulary; ``ref`` is what ``of``, ``retry_of`` and ``call_id``
    point at until the document assigns the real ``step_id``. ``at`` is when the step was recorded,
    stamped by the loop at creation because nothing downstream can recover a time it never saw
    (S22); it is empty only for a step a caller builds by hand, and assembly says what it does then.
    """

    ref: str
    step_type: str
    fields: Mapping[str, object]
    at: str = ""


@dataclass(frozen=True)
class RunResult:
    steps: tuple[Step, ...]
    stop_reason: str
    consumed_tokens: int

    def __post_init__(self) -> None:
        # §V/S17: a stop reason states what happened, so an undeclared one is refused here rather
        # than left for a reader to interpret. A bare literal is how a record starts lying.
        if self.stop_reason not in STOP_REASONS:
            raise ValueError(
                f"unknown stop reason {self.stop_reason!r}; expected one of {sorted(STOP_REASONS)}"
            )


class Backend(Protocol):
    """The seam. One implementation talks to a provider; a test scripts the answers."""

    def next_step(self, turn: Turn) -> Reply: ...


class BackendFailure(Exception):
    """A backend failure whose kind decides whether it is retried (§V)."""

    kind: str
    message: str

    def __init__(self, kind: str, message: str) -> None:
        if kind not in ERROR_KINDS:
            raise ValueError(f"unknown failure kind {kind!r}; expected one of {sorted(ERROR_KINDS)}")
        self.kind = kind
        self.message = message
        super().__init__(f"{kind}: {message}")


class TransientFailure(BackendFailure):
    """Network, rate limit, provider timeout: retryable, and every attempt is a visible node.

    ``retry_after_ms`` is the delay the provider itself named, when it named one — a 429\'s
    ``Retry-After`` is the provider saying when to come back, so the loop waits that long instead of
    the declared pattern (S25). It is ``None`` when nothing was said, a value the provider made up is
    never invented here, and the declared backoff is used instead.
    """

    def __init__(self, kind: str, message: str, retry_after_ms: int | None = None) -> None:
        if kind not in TRANSIENT_ERROR_KINDS:
            raise ValueError(
                f"{kind!r} is not a transient failure kind; "
                f"expected one of {sorted(TRANSIENT_ERROR_KINDS)}"
            )
        if retry_after_ms is not None and retry_after_ms < 0:
            raise ValueError(f"retry_after_ms cannot be negative, got {retry_after_ms}")
        self.retry_after_ms = retry_after_ms
        super().__init__(kind, message)


class LogicFailure(BackendFailure):
    """Invalid tool, malformed step, impossible state: recorded, never retried into agreement."""

    def __init__(self, kind: str, message: str) -> None:
        if kind not in LOGIC_ERROR_KINDS:
            raise ValueError(
                f"{kind!r} is not a logic failure kind; expected one of {sorted(LOGIC_ERROR_KINDS)}"
            )
        super().__init__(kind, message)


class _UnencodableArguments(LogicFailure):
    """Tool arguments ``json`` cannot encode, carrying the call that asked for them.

    A logic failure, so the run aborts; private, because nothing outside this module records or
    classifies it. ``call_id`` is what lets :func:`run` name the offending call in the recorded
    ``error`` step, so the producer can translate it to the id it writes (§2 VI); the message
    names only the tool, because a provider chooses the id and those bytes never travel as prose.
    """

    def __init__(self, call_id: str, tool: str, reason: str) -> None:
        self.call_id = call_id
        self.tool = tool
        super().__init__(
            "malformed_step",
            f"a tool call to {tool} has arguments the wire cannot encode: {reason}",
        )


def run(
    backend: Backend,
    caps: Caps,
    *,
    execute_tool: Callable[[ToolRequest], str],
    sleep: Callable[[float], None] = time.sleep,
    messages: Sequence[Mapping[str, object]] = (),
    tools: Sequence[Mapping[str, object]] = (),
) -> RunResult:
    """Drive the loop until it decides, hits a cap, or a failure ends it.

    ``messages`` is the conversation the run starts from and ``tools`` the surface the model may
    call; both are handed to every :class:`Turn`, together with what the run itself appends: an
    assistant entry naming the calls a reply asked for, and one ``tool`` entry per executed call
    carrying that tool's summary. Nothing is passed by side channel, because a backend that could
    not see a tool result could not answer the request that produced it (§3, S16).

    ``execute_tool`` runs a tool the model asked for and returns a short summary. It is a parameter
    rather than an import so the loop stays testable with a stand-in, and so the tool surface is a
    decision of the assembly unit rather than a hidden default.

    ``sleep`` takes the seconds a recorded backoff asks for. It is a parameter for the same reason
    ``execute_tool`` is: the record claims a delay, so a test has to be able to observe that delay
    without spending it, while a real run really does wait on it.
    """
    steps: list[Step] = []
    consumed = 0
    turn = 1
    # Plain dicts, not the caller's mappings: the history grows during the run, and a frozen
    # caller's sequence must not be mutated by that growth.
    history: list[dict[str, object]] = [dict(message) for message in messages]
    surface: tuple[Mapping[str, object], ...] = tuple(tools)

    while True:
        if len(steps) >= caps.max_steps:
            return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)

        remaining = caps.max_tokens - consumed
        if remaining < 1:
            return RunResult(tuple(steps), STOP_MAX_TOKENS, consumed)

        attempt = 1
        while True:
            # The retry loop spends from the same budget as everything else, so the cap is checked
            # here and every step below is recorded through ``_record``. A call made but not
            # recordable would be an attempt §V cannot see, so the check comes before the call.
            if len(steps) >= caps.max_steps:
                return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
            call_id = f"model-{turn}a{attempt}"
            try:
                reply = backend.next_step(
                    Turn(
                        number=turn,
                        max_tokens=remaining,
                        messages=tuple(history),
                        # A turn owns its copy of the surface: a backend that edits a definition it
                        # was handed must not edit what every later turn sees (advisory
                        # ``R3-tools-surface-shared``). Deep, because the nested ``function``
                        # mapping is where a definition's name and parameters live.
                        tools=copy.deepcopy(surface),
                    )
                )
            except TransientFailure as failure:
                # §V order: the failed attempt, its error, then the retry.
                if not _record(steps, caps, _attempt_step(call_id, turn, attempt, failure)):
                    return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
                if not _record(steps, caps, _error_step(call_id, failure)):
                    return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
                if attempt > caps.max_retries:
                    return RunResult(tuple(steps), STOP_TRANSIENT_FAILURE_EXHAUSTED, consumed)
                retried = f"model-{turn}a{attempt + 1}"
                # S25: the provider's own `Retry-After` is the delay it asked for, so it wins over
                # the declared pattern; a number this loop made up under a 429 spends the retry to
                # be refused again. `None` means nothing was said, and the pattern applies.
                delay_ms = (
                    failure.retry_after_ms
                    if failure.retry_after_ms is not None
                    else caps.backoff_for(attempt)
                )
                # A retry announces a call that has not been made yet, so it is recorded only when
                # the attempt it names has room too. Recording it at the edge of the cap would leave
                # the record naming a call no step ever carries: the invented retry §V forbids.
                if len(steps) + 2 > caps.max_steps:
                    return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
                retry_step = Step(
                    ref=f"{call_id}-retry",
                    step_type="retry",
                    at=_instant(),
                    fields={
                        "retry_of": call_id,
                        "call_id": retried,
                        "attempt": attempt + 1,
                        "backoff_ms": delay_ms,
                    },
                )
                if not _record(steps, caps, retry_step):
                    return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
                # The delay is waited, not merely written down: a retry that hits the provider that
                # just rate-limited us within milliseconds is not the backoff §V asks for.
                sleep(delay_ms / 1000)
                attempt += 1
                continue
            except LogicFailure as failure:
                if not _record(steps, caps, _attempt_step(call_id, turn, attempt, failure)):
                    return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
                if not _record(steps, caps, _error_step(call_id, failure)):
                    return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
                return RunResult(tuple(steps), STOP_LOGIC_FAILURE, consumed)

            consumed += reply.usage
            overrun = consumed > caps.max_tokens
            fields: dict[str, object] = {
                "call_id": call_id,
                "turn": turn,
                "attempt": attempt,
                "status": "ok",
                "usage": reply.usage,
                "text": reply.text,
            }
            if overrun:
                # §V: the record says what happened. A provider that overshot is a fact about the
                # run, so it is written down before the cap stops the loop instead of rounded away.
                fields["x_budget_exceeded"] = True
            if not _record(
                steps, caps, Step(ref=call_id, step_type="model_call", fields=fields, at=_instant())
            ):
                return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
            if overrun:
                return RunResult(tuple(steps), STOP_MAX_TOKENS, consumed)
            break

        if not reply.tool_requests:
            return RunResult(tuple(steps), STOP_FINISHED, consumed)

        # What the model asked for, in the wire shape it asked in, so the next request can carry
        # both the request and its answers (§3, S16). Arguments JSON cannot encode are a
        # ``malformed_step`` recorded against the call that asked for them: serializing outside a
        # guard is how a ``TypeError`` escapes ``run`` with no step and no stop reason (§V, S17).
        try:
            assistant = _assistant_message(reply)
        except _UnencodableArguments as failure:
            # S21: the call the model asked for is a call the model made, so it is recorded as the
            # failed call it is before the `error` step that restates it. Without the row, `error.of`
            # named a call no step carried and no assembly could write the abort §V requires.
            if not _record(steps, caps, _uncarriable_step(failure)):
                return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
            if not _record(steps, caps, _error_step(failure.call_id, failure)):
                return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
            return RunResult(tuple(steps), STOP_LOGIC_FAILURE, consumed)
        history.append(assistant)

        for request in reply.tool_requests:
            # Same rule as a model call: the tool runs only if its step has room, so nothing is
            # executed that the record cannot show.
            if len(steps) >= caps.max_steps:
                return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
            try:
                summary = execute_tool(request)
            except BackendFailure as failure:
                # An invalid tool is a logic failure, and a tool is not retried in this unit, so
                # either kind records the failed call and its error and ends the run.
                if not _record(steps, caps, _failed_tool_step(request, failure)):
                    return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
                if not _record(steps, caps, _error_step(request.call_id, failure)):
                    return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
                return RunResult(tuple(steps), _stop_reason_for(failure), consumed)
            tool_step = Step(
                ref=request.call_id,
                step_type="tool_call",
                at=_instant(),
                fields={
                    "call_id": request.call_id,
                    "tool": request.tool,
                    "attempt": 1,
                    "status": "ok",
                    "arguments": dict(request.arguments),
                    "result_summary": summary[:ERROR_MESSAGE_LIMIT],
                },
            )
            if not _record(steps, caps, tool_step):
                return RunResult(tuple(steps), STOP_MAX_STEPS, consumed)
            history.append(
                {"role": "tool", "tool_call_id": request.call_id, "content": summary}
            )
        turn += 1


def _record(steps: list[Step], caps: Caps, step: Step) -> bool:
    """Append ``step`` while the budget still has room, and report whether it landed.

    Every append in this module goes through here, because a step is exactly what
    ``Session.step_count`` will count: appending without this check is how a cap of twelve ends up
    with a nineteen-row trace. A ``False`` return means the caller must stop the run at once, with
    no further step and no further backend call.
    """
    if len(steps) >= caps.max_steps:
        return False
    steps.append(step)
    return True


def _stop_reason_for(failure: BackendFailure) -> str:
    """Why a failed tool ends the run, decided by the kind and not by the class.

    A tool is never retried here, so both kinds stop it; but ``invalid_tool`` is a logic failure even
    if it arrived as a plain :class:`BackendFailure`, and the record must not name another stop. A
    transient tool failure is ``tool_failure``, never an exhausted retry budget: nothing was retried,
    and a record that claims otherwise reports a retry that did not happen (§V, S17).
    """
    return STOP_LOGIC_FAILURE if failure.kind in LOGIC_ERROR_KINDS else STOP_TOOL_FAILURE


def _assistant_message(reply: Reply) -> dict[str, object]:
    """The assistant turn in chat-completions shape: its text and the calls it asked for.

    ``arguments`` is JSON text there, not an object, so a backend can send the entry unchanged.
    A value ``json`` cannot encode raises :class:`_UnencodableArguments`, which names the call that
    asked for it, instead of the bare ``TypeError``/``ValueError`` the encoder raises: the caller
    records that as the ``malformed_step`` it is (§V, S17).
    """
    return {
        "role": "assistant",
        "content": reply.text,
        "tool_calls": [_tool_call_entry(request) for request in reply.tool_requests],
    }


def _tool_call_entry(request: ToolRequest) -> dict[str, object]:
    """One ``tool_calls`` entry, with its arguments encoded inside the only guard they get."""
    try:
        arguments = json.dumps(dict(request.arguments))
    except (TypeError, ValueError) as error:
        # ``TypeError`` is a value with no JSON form; ``ValueError`` is a circular reference. Both
        # are statements this wire cannot carry, so neither may leave as a bare exception.
        raise _UnencodableArguments(request.call_id, request.tool, str(error)) from None
    return {
        "id": request.call_id,
        "type": "function",
        "function": {"name": request.tool, "arguments": arguments},
    }


def _failed_tool_step(request: ToolRequest, failure: BackendFailure) -> Step:
    return Step(
        ref=request.call_id,
        step_type="tool_call",
        at=_instant(),
        fields={
            "call_id": request.call_id,
            "tool": request.tool,
            "attempt": 1,
            "status": "error",
            "arguments": dict(request.arguments),
            "error_kind": failure.kind,
            "error_message": failure.message[:ERROR_MESSAGE_LIMIT],
        },
    )


def _uncarriable_step(failure: _UnencodableArguments) -> Step:
    """The call whose arguments JSON cannot encode, as the failed call it is (S21).

    It carries no ``arguments`` field at all: the values have no legal rendering, so any stand-in
    would be the filled-in partial result §V forbids, and the trace allows ``args`` to be absent
    exactly on a failed call. The error message already names the call, so a reader is not left
    guessing which row the abort belongs to.
    """
    return Step(
        ref=failure.call_id,
        step_type="tool_call",
        at=_instant(),
        fields={
            "call_id": failure.call_id,
            "tool": failure.tool,
            "attempt": 1,
            "status": "error",
            "error_kind": failure.kind,
            "error_message": failure.message[:ERROR_MESSAGE_LIMIT],
        },
    )


def _attempt_step(call_id: str, turn: int, attempt: int, failure: BackendFailure) -> Step:
    return Step(
        ref=call_id,
        step_type="model_call",
        at=_instant(),
        fields={
            "call_id": call_id,
            "turn": turn,
            "attempt": attempt,
            "status": "error",
            "error_kind": failure.kind,
            "error_message": failure.message[:ERROR_MESSAGE_LIMIT],
        },
    )


def _error_step(call_id: str, failure: BackendFailure) -> Step:
    return Step(
        ref=f"{call_id}-error",
        step_type="error",
        at=_instant(),
        fields={
            "of": call_id,
            "error_kind": failure.kind,
            "error_message": failure.message[:ERROR_MESSAGE_LIMIT],
        },
    )
