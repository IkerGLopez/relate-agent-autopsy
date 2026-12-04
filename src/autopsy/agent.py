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
``logic_failure``, a :class:`TransientFailure` as ``transient_failure_exhausted``. Tool retries are
not implemented in this unit. Only :class:`BackendFailure` is caught there: any other exception is a
programming error, and swallowing it would hide a defect behind a clean-looking trace.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Mapping, Protocol, Sequence

from autopsy.traces import ERROR_KINDS, ERROR_MESSAGE_LIMIT, LOGIC_ERROR_KINDS, TRANSIENT_ERROR_KINDS

#: Why a run stopped. Closed on purpose: a new reason is a decision about what the record says, so it
#: is named here and not spelled inline at a call site.
STOP_REASONS = frozenset(
    {"finished", "max_steps", "max_tokens", "logic_failure", "transient_failure_exhausted"}
)

#: The default backoff pattern, in milliseconds. Two retries, the same shape `s3` records.
DEFAULT_BACKOFF_MS = (1000, 4000)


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
    """One request for a model reply, carrying what is left of the budget."""

    number: int
    max_tokens: int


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
    point at until the document assigns the real ``step_id``.
    """

    ref: str
    step_type: str
    fields: Mapping[str, object]


@dataclass(frozen=True)
class RunResult:
    steps: tuple[Step, ...]
    stop_reason: str
    consumed_tokens: int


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
    """Network, rate limit, provider timeout: retryable, and every attempt is a visible node."""

    def __init__(self, kind: str, message: str) -> None:
        if kind not in TRANSIENT_ERROR_KINDS:
            raise ValueError(
                f"{kind!r} is not a transient failure kind; "
                f"expected one of {sorted(TRANSIENT_ERROR_KINDS)}"
            )
        super().__init__(kind, message)


class LogicFailure(BackendFailure):
    """Invalid tool, malformed step, impossible state: recorded, never retried into agreement."""

    def __init__(self, kind: str, message: str) -> None:
        if kind not in LOGIC_ERROR_KINDS:
            raise ValueError(
                f"{kind!r} is not a logic failure kind; expected one of {sorted(LOGIC_ERROR_KINDS)}"
            )
        super().__init__(kind, message)


def run(
    backend: Backend,
    caps: Caps,
    *,
    execute_tool: Callable[[ToolRequest], str],
    sleep: Callable[[float], None] = time.sleep,
) -> RunResult:
    """Drive the loop until it decides, hits a cap, or a failure ends it.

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

    while True:
        if len(steps) >= caps.max_steps:
            return RunResult(tuple(steps), "max_steps", consumed)

        remaining = caps.max_tokens - consumed
        if remaining < 1:
            return RunResult(tuple(steps), "max_tokens", consumed)

        attempt = 1
        while True:
            # The retry loop spends from the same budget as everything else, so the cap is checked
            # here and every step below is recorded through ``_record``. A call made but not
            # recordable would be an attempt §V cannot see, so the check comes before the call.
            if len(steps) >= caps.max_steps:
                return RunResult(tuple(steps), "max_steps", consumed)
            call_id = f"model-{turn}a{attempt}"
            try:
                reply = backend.next_step(Turn(number=turn, max_tokens=remaining))
            except TransientFailure as failure:
                # §V order: the failed attempt, its error, then the retry.
                if not _record(steps, caps, _attempt_step(call_id, turn, attempt, failure)):
                    return RunResult(tuple(steps), "max_steps", consumed)
                if not _record(steps, caps, _error_step(call_id, failure)):
                    return RunResult(tuple(steps), "max_steps", consumed)
                if attempt > caps.max_retries:
                    return RunResult(tuple(steps), "transient_failure_exhausted", consumed)
                retried = f"model-{turn}a{attempt + 1}"
                delay_ms = caps.backoff_for(attempt)
                # A retry announces a call that has not been made yet, so it is recorded only when
                # the attempt it names has room too. Recording it at the edge of the cap would leave
                # the record naming a call no step ever carries: the invented retry §V forbids.
                if len(steps) + 2 > caps.max_steps:
                    return RunResult(tuple(steps), "max_steps", consumed)
                retry_step = Step(
                    ref=f"{call_id}-retry",
                    step_type="retry",
                    fields={
                        "retry_of": call_id,
                        "call_id": retried,
                        "attempt": attempt + 1,
                        "backoff_ms": delay_ms,
                    },
                )
                if not _record(steps, caps, retry_step):
                    return RunResult(tuple(steps), "max_steps", consumed)
                # The delay is waited, not merely written down: a retry that hits the provider that
                # just rate-limited us within milliseconds is not the backoff §V asks for.
                sleep(delay_ms / 1000)
                attempt += 1
                continue
            except LogicFailure as failure:
                if not _record(steps, caps, _attempt_step(call_id, turn, attempt, failure)):
                    return RunResult(tuple(steps), "max_steps", consumed)
                if not _record(steps, caps, _error_step(call_id, failure)):
                    return RunResult(tuple(steps), "max_steps", consumed)
                return RunResult(tuple(steps), "logic_failure", consumed)

            consumed += reply.usage
            overrun = consumed > caps.max_tokens
            fields: dict[str, object] = {
                "call_id": call_id,
                "turn": turn,
                "attempt": attempt,
                "status": "ok",
                "usage": reply.usage,
            }
            if overrun:
                # §V: the record says what happened. A provider that overshot is a fact about the
                # run, so it is written down before the cap stops the loop instead of rounded away.
                fields["x_budget_exceeded"] = True
            if not _record(steps, caps, Step(ref=call_id, step_type="model_call", fields=fields)):
                return RunResult(tuple(steps), "max_steps", consumed)
            if overrun:
                return RunResult(tuple(steps), "max_tokens", consumed)
            break

        if not reply.tool_requests:
            return RunResult(tuple(steps), "finished", consumed)

        for request in reply.tool_requests:
            # Same rule as a model call: the tool runs only if its step has room, so nothing is
            # executed that the record cannot show.
            if len(steps) >= caps.max_steps:
                return RunResult(tuple(steps), "max_steps", consumed)
            try:
                summary = execute_tool(request)
            except BackendFailure as failure:
                # An invalid tool is a logic failure, and a tool is not retried in this unit, so
                # either kind records the failed call and its error and ends the run.
                if not _record(steps, caps, _failed_tool_step(request, failure)):
                    return RunResult(tuple(steps), "max_steps", consumed)
                if not _record(steps, caps, _error_step(request.call_id, failure)):
                    return RunResult(tuple(steps), "max_steps", consumed)
                return RunResult(tuple(steps), _stop_reason_for(failure), consumed)
            tool_step = Step(
                ref=request.call_id,
                step_type="tool_call",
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
                return RunResult(tuple(steps), "max_steps", consumed)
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
    if it arrived as a plain :class:`BackendFailure`, and the record must not name another stop.
    """
    return "logic_failure" if failure.kind in LOGIC_ERROR_KINDS else "transient_failure_exhausted"


def _failed_tool_step(request: ToolRequest, failure: BackendFailure) -> Step:
    return Step(
        ref=request.call_id,
        step_type="tool_call",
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


def _attempt_step(call_id: str, turn: int, attempt: int, failure: BackendFailure) -> Step:
    return Step(
        ref=call_id,
        step_type="model_call",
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
        fields={
            "of": call_id,
            "error_kind": failure.kind,
            "error_message": failure.message[:ERROR_MESSAGE_LIMIT],
        },
    )
