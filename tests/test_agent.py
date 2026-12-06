"""T1 of ``odd/tasks/m7-live-path.md``: the loop, the caps and the failure classifier.

``CONSTITUTION.md`` §3 gives the agent loop one seam and two implementations. This file pins the
seam's contract with no network, no key and no provider: a scripted backend stands in for every
model, so the four rules a live run must obey are provable before one byte is spent.

The trace *document* is not assembled here — ``traces.py`` owns that, and T2 owns the mapping.
What is pinned here is the loop's own behaviour, which is what makes §V observable: an attempt that
failed, its error and its retry are three recorded steps, and a logic failure ends the run.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest

from autopsy.agent import (
    STOP_FINISHED,
    STOP_LOGIC_FAILURE,
    STOP_MAX_STEPS,
    STOP_MAX_TOKENS,
    STOP_REASONS,
    STOP_TOOL_FAILURE,
    STOP_TRANSIENT_FAILURE_EXHAUSTED,
    Caps,
    LogicFailure,
    Reply,
    RunResult,
    ToolRequest,
    TransientFailure,
    run,
)


class Scripted:
    """A backend that answers from a script and remembers what it was asked."""

    def __init__(self, *answers: Reply | Exception) -> None:
        self._answers = list(answers)
        self.asked: list[Any] = []

    def next_step(self, turn: Any) -> Reply:
        self.asked.append(turn)
        if self._answers:
            answer = self._answers.pop(0)
        else:
            answer = Reply(text="the script ran out", usage=1)
        if isinstance(answer, Exception):
            raise answer
        return answer


def answered(usage: int = 10, tools: tuple[ToolRequest, ...] = ()) -> Reply:
    return Reply(text="done", usage=usage, tool_requests=tools)


def a_tool_call(number: int = 1) -> tuple[ToolRequest, ...]:
    return (ToolRequest(call_id=f"c{number}", tool="read_document", arguments={"doc_id": "doc"}),)


def transient(kind: str = "rate_limit") -> TransientFailure:
    return TransientFailure(kind, "429 from the provider")


def no_op(_request: ToolRequest) -> str:
    return "read"


def test_caps_refuse_a_budget_that_could_not_be_enforced() -> None:
    with pytest.raises(ValueError):
        Caps(max_steps=0, max_tokens=100)
    with pytest.raises(ValueError):
        Caps(max_steps=1, max_tokens=0)


def test_a_failure_kind_can_only_be_built_in_its_own_class() -> None:
    with pytest.raises(ValueError):
        TransientFailure("invalid_tool", "a logic kind is not transient")
    with pytest.raises(ValueError):
        LogicFailure("rate_limit", "a transient kind is not logic")
    with pytest.raises(ValueError):
        TransientFailure("nonsense", "not a kind at all")


def test_the_step_cap_stops_before_an_over_budget_call() -> None:
    backend = Scripted(*[answered(tools=a_tool_call(number)) for number in range(10)])

    result = run(backend, Caps(max_steps=4, max_tokens=1000), execute_tool=no_op)

    assert len(backend.asked) == 2
    assert result.stop_reason == "max_steps"
    assert [step.step_type for step in result.steps].count("tool_call") == 2


def test_the_token_cap_is_sent_as_the_remaining_budget() -> None:
    backend = Scripted(
        answered(usage=40, tools=a_tool_call(1)),
        answered(usage=10),
    )

    result = run(backend, Caps(max_steps=5, max_tokens=100), execute_tool=no_op)

    assert [turn.max_tokens for turn in backend.asked] == [100, 60]
    assert result.consumed_tokens == 50


def test_a_transient_failure_records_the_attempt_its_error_and_the_retry() -> None:
    backend = Scripted(transient(), answered(usage=10))

    result = run(
        backend,
        Caps(max_steps=5, max_tokens=1000),
        execute_tool=no_op,
        sleep=lambda seconds: None,
    )

    assert [step.step_type for step in result.steps] == ["model_call", "error", "retry", "model_call"]
    attempt, error, retry, _second = result.steps
    assert attempt.fields["status"] == "error"
    assert attempt.fields["error_kind"] == "rate_limit"
    assert error.fields["of"] == attempt.ref
    assert retry.fields["attempt"] == 2
    assert retry.fields["backoff_ms"] == Caps(max_steps=5, max_tokens=1000).backoff_ms[0]
    assert result.stop_reason == "finished"


def test_a_logic_failure_aborts_without_a_retry() -> None:
    backend = Scripted(LogicFailure("malformed_step", "the reply is not the agreed JSON"))

    result = run(backend, Caps(max_steps=5, max_tokens=1000), execute_tool=no_op)

    assert len(backend.asked) == 1
    assert [step.step_type for step in result.steps] == ["model_call", "error"]
    assert result.steps[-1].fields["error_kind"] == "malformed_step"
    assert result.stop_reason == "logic_failure"


def test_the_retry_budget_is_bounded() -> None:
    backend = Scripted(*[transient() for _ in range(10)])

    result = run(
        backend,
        Caps(max_steps=9, max_tokens=1000, max_retries=2),
        execute_tool=no_op,
        sleep=lambda seconds: None,
    )

    assert len(backend.asked) == 3
    assert result.stop_reason == "transient_failure_exhausted"


def test_the_step_cap_holds_through_a_retry_storm() -> None:
    backend = Scripted(*[transient() for _ in range(10)])

    result = run(
        backend,
        Caps(max_steps=3, max_tokens=1000, max_retries=5),
        execute_tool=no_op,
    )

    assert len(result.steps) <= 3
    assert result.stop_reason == "max_steps"


def test_a_one_step_cap_cannot_be_overrun_by_a_retry() -> None:
    backend = Scripted(transient(), answered(usage=10))

    result = run(backend, Caps(max_steps=1, max_tokens=1000), execute_tool=no_op)

    assert len(result.steps) == 1
    assert result.stop_reason == "max_steps"


def test_a_tool_that_cannot_run_aborts_and_is_recorded() -> None:
    backend = Scripted(answered(usage=10, tools=a_tool_call(1)))

    def refuses(_request: ToolRequest) -> str:
        raise LogicFailure("invalid_tool", "there is no tool named read_document")

    result = run(backend, Caps(max_steps=5, max_tokens=1000), execute_tool=refuses)

    assert result.stop_reason == "logic_failure"
    call, error = result.steps[-2:]
    assert call.step_type == "tool_call"
    assert call.fields["status"] == "error"
    assert call.fields["error_kind"] == "invalid_tool"
    assert call.fields["error_message"] == "there is no tool named read_document"
    assert error.step_type == "error"
    assert error.fields["of"] == call.ref


def test_a_retry_step_is_only_recorded_when_the_retry_can_run() -> None:
    """§V: a retry the record announces must be a call the run can still make.

    The storm's cap of three lands on the retry itself, so recording it would leave the record
    naming ``model-1a2`` while no step ever carries that call.
    """
    backend = Scripted(*[transient() for _ in range(10)])

    result = run(
        backend,
        Caps(max_steps=3, max_tokens=1000, max_retries=5),
        execute_tool=no_op,
        sleep=lambda seconds: None,
    )

    assert result.stop_reason == "max_steps"
    assert len(result.steps) <= 3
    invented = [
        step.fields["call_id"]
        for index, step in enumerate(result.steps)
        if step.step_type == "retry"
        and step.fields["call_id"]
        not in {later.ref for later in result.steps[index + 1 :] if later.step_type == "model_call"}
    ]
    assert invented == []


def test_the_backoff_is_waited_before_the_retry() -> None:
    """§V: retries happen *with backoff*, so the recorded delay is a delay that elapsed."""
    events: list[str] = []
    waits: list[float] = []

    class OnceTransient:
        """One transient answer, then a decision; every call is stamped in ``events``."""

        def __init__(self) -> None:
            self._answers: list[Reply | Exception] = [transient(), answered(usage=10)]

        def next_step(self, turn: Any) -> Reply:
            events.append("call")
            answer = self._answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

    result = run(
        OnceTransient(),
        Caps(max_steps=5, max_tokens=1000),
        execute_tool=no_op,
        sleep=lambda seconds: (waits.append(seconds), events.append("sleep")),
    )

    assert waits == [1.0]
    assert events == ["call", "sleep", "call"]
    assert result.stop_reason == "finished"


def test_a_reported_overrun_stops_the_run_and_is_recorded() -> None:
    backend = Scripted(answered(usage=120, tools=a_tool_call(1)))

    result = run(backend, Caps(max_steps=5, max_tokens=100), execute_tool=no_op)

    assert result.stop_reason == "max_tokens"
    assert result.consumed_tokens == 120
    assert result.steps[0].fields["x_budget_exceeded"] is True


def test_the_seam_carries_the_conversation_and_the_tool_surface() -> None:
    """§3 names the seam ``next_step(messages, tools)``, so a backend sees the conversation."""
    backend = Scripted(answered(usage=10))

    result = run(
        backend,
        Caps(max_steps=5, max_tokens=1000),
        execute_tool=no_op,
        messages=[{"role": "user", "content": "why?"}],
        tools=[{"type": "function", "function": {"name": "read_document"}}],
    )

    assert result.stop_reason == "finished"
    first = backend.asked[0]
    assert first.messages == ({"role": "user", "content": "why?"},)
    assert first.tools == ({"type": "function", "function": {"name": "read_document"}},)


def test_a_tool_result_reaches_the_next_turn() -> None:
    """A tool result the model asked for reaches the next request, in chat-completions shape."""
    backend = Scripted(answered(usage=5, tools=a_tool_call(1)), answered(usage=5))

    def reads(_request: ToolRequest) -> str:
        return "the refund window is thirty days"

    result = run(backend, Caps(max_steps=8, max_tokens=1000), execute_tool=reads)

    assert result.stop_reason == "finished"
    assert len(backend.asked) == 2
    messages = list(backend.asked[1].messages)
    tool_entries = [message for message in messages if message["role"] == "tool"]
    assert tool_entries == [
        {"role": "tool", "tool_call_id": "c1", "content": "the refund window is thirty days"}
    ]
    assistant = messages[messages.index(tool_entries[0]) - 1]
    assert assistant["role"] == "assistant"
    assert [call["id"] for call in assistant["tool_calls"]] == ["c1"]  # type: ignore[index]


def test_the_model_text_is_recorded_on_the_model_call_step() -> None:
    """§4 requires ``output_ref`` for the model's text, so the loop must carry it out."""
    backend = Scripted(Reply(text="hola", usage=4))

    result = run(backend, Caps(max_steps=3, max_tokens=100), execute_tool=no_op)

    model_call = result.steps[0]
    assert model_call.step_type == "model_call"
    assert model_call.fields["text"] == "hola"


def test_every_stop_reason_is_one_of_the_declared_set() -> None:
    """S17: a reason says what happened, is declared, and never arrives as a bare literal."""

    def refuses(_request: ToolRequest) -> str:
        raise LogicFailure("invalid_tool", "there is no tool named read_document")

    def rate_limited(_request: ToolRequest) -> str:
        raise TransientFailure("rate_limit", "429 from the tool")

    # Every reason ``run`` can return, keyed by the ending that produces it. The expected value is a
    # constant and not a literal, so the assertion says which one the loop returned, not merely that
    # some string matched.
    endings: dict[str, tuple[Caps, list[Reply | Exception], str, Callable[[ToolRequest], str]]] = {
        "finish": (Caps(max_steps=5, max_tokens=1000), [answered(usage=10)], STOP_FINISHED, no_op),
        "step cap": (
            Caps(max_steps=2, max_tokens=1000),
            [answered(usage=10, tools=a_tool_call(number)) for number in range(1, 6)],
            STOP_MAX_STEPS,
            no_op,
        ),
        "token cap": (
            Caps(max_steps=5, max_tokens=50),
            [answered(usage=60)],
            STOP_MAX_TOKENS,
            no_op,
        ),
        "retry storm": (
            Caps(max_steps=9, max_tokens=1000, max_retries=1),
            [transient() for _ in range(5)],
            STOP_TRANSIENT_FAILURE_EXHAUSTED,
            no_op,
        ),
        "logic failure": (
            Caps(max_steps=5, max_tokens=1000),
            [answered(usage=10, tools=a_tool_call(1))],
            STOP_LOGIC_FAILURE,
            refuses,
        ),
        "tool failure": (
            Caps(max_steps=6, max_tokens=1000),
            [answered(usage=5, tools=a_tool_call(1))],
            STOP_TOOL_FAILURE,
            rate_limited,
        ),
    }

    observed: dict[str, str] = {}
    for name, (caps, script, _expected, execute_tool) in endings.items():
        result = run(Scripted(*script), caps, execute_tool=execute_tool, sleep=lambda seconds: None)
        assert result.stop_reason in STOP_REASONS, name
        observed[name] = result.stop_reason

    assert observed == {name: expected for name, (_, _, expected, _) in endings.items()}
    # The words themselves, not the constants they are reached through: an assertion whose two
    # sides are both built from `STOP_*` can only fail when two constants collapse into one value,
    # so it pins distinctness and never a spelling. These words leave the process (they are validated
    # on every `RunResult` and a producer writes the stop reason into its trace), so a rename is a
    # change a reader would be told about. Pinning them is what makes that rename fail here first.
    assert STOP_REASONS == {
        "finished",
        "max_steps",
        "max_tokens",
        "transient_failure_exhausted",
        "logic_failure",
        "tool_failure",
    }
    with pytest.raises(ValueError):
        RunResult(steps=(), stop_reason="exhausted", consumed_tokens=0)


def test_an_unretried_tool_failure_is_not_an_exhausted_retry() -> None:
    """§V: a tool failure that is never retried is not a retry budget that ran out."""
    backend = Scripted(answered(usage=5, tools=a_tool_call(1)))

    def rate_limited(_request: ToolRequest) -> str:
        raise TransientFailure("rate_limit", "429 from the tool")

    result = run(backend, Caps(max_steps=6, max_tokens=1000), execute_tool=rate_limited)

    assert result.stop_reason == "tool_failure"
    assert len(backend.asked) == 1


def test_unencodable_arguments_end_the_run_as_a_malformed_step() -> None:
    """§V, `R1-assistant-serialize-escape`: nothing escapes ``run`` from the serialize path.

    A set has no JSON form, so ``json.dumps`` raises ``TypeError`` on the way into the assistant
    entry the next request carries. An exception out of ``run`` would leave the record with no step
    and no stop reason, so the failure is recorded against the call that asked for the arguments
    and ends the run as the ``malformed_step`` it is.
    """
    executed: list[str] = []
    call = ToolRequest(
        call_id="c-unencodable", tool="read_document", arguments={"tags": {"a", "b"}}
    )
    backend = Scripted(answered(usage=5, tools=(call,)), answered(usage=5))

    result = run(
        backend,
        Caps(max_steps=8, max_tokens=1000),
        execute_tool=lambda request: (executed.append(request.call_id), "read")[1],
    )

    assert result.stop_reason == "logic_failure"
    # S21: the call that asked for the unencodable arguments is *recorded* as the failed call it
    # is, so the abort names a row the record carries. Without it, `error.of` pointed at a call no
    # step held and the trace was unassemblable: an abort §V requires could not be written down.
    assert [step.step_type for step in result.steps] == ["model_call", "tool_call", "error"]
    failed = result.steps[1]
    assert failed.ref == "c-unencodable"
    assert failed.fields["call_id"] == "c-unencodable"
    assert failed.fields["tool"] == "read_document"
    assert failed.fields["status"] == "error"
    assert failed.fields["error_kind"] == "malformed_step"
    # No `arguments`: they have no legal rendering, and a stand-in would be the filled-in partial
    # result §V forbids. The trace allows `args` to be absent exactly on a failed call.
    assert "arguments" not in failed.fields
    error = result.steps[-1]
    assert error.fields["of"] == "c-unencodable"
    assert error.fields["error_kind"] == "malformed_step"
    # §2 VI: the id stays in `fields["call_id"]`/`fields["of"]` and never in prose.
    assert "c-unencodable" not in str(error.fields["error_message"])
    # The abort is the end of the run: nothing ran, and the backend was not asked to answer again.
    assert executed == []
    assert len(backend.asked) == 1


def test_a_provider_id_that_looks_like_a_card_never_reaches_the_error_message() -> None:
    """§2 VI: a provider chooses its own `call_id`, so no message may carry those bytes.

    `sanitize.py` refuses any 13-to-19 digit run as a personal-shaped value, and `record` rewrites
    every recorded id to `<session_id>-tc<n>` (T5), so a provider that numbers its calls with a
    digit run is legitimate as long as the id stays in the field. A message that embeds it would
    abort a run whose record is clean.
    """
    call = ToolRequest(
        call_id="4111111111111111", tool="read_document", arguments={"tags": {"a", "b"}}
    )
    backend = Scripted(answered(usage=5, tools=(call,)), answered(usage=5))

    result = run(backend, Caps(max_steps=8, max_tokens=1000), execute_tool=no_op)

    assert result.stop_reason == "logic_failure"
    assert result.steps[1].fields["call_id"] == "4111111111111111"
    error = result.steps[-1]
    assert error.fields["of"] == "4111111111111111"
    assert re.search(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)", str(error.fields["error_message"])) is None
    assert "read_document" in str(error.fields["error_message"])


def test_every_recorded_step_says_when_it_happened() -> None:
    """S22: `at` is where the step happened, and the loop is the only stage that knows.

    A trace requires `at` on every step and refuses a step earlier than its predecessor, so a
    producer that stamped one instant for a whole run would claim a minute of work happened at one
    moment. The loop stamps each step as it appends it, and the stamps are non-decreasing because
    time is.
    """
    backend = Scripted(answered(usage=5, tools=a_tool_call(1)), transient(), answered(usage=5))

    result = run(
        backend,
        Caps(max_steps=8, max_tokens=1000, max_retries=1),
        execute_tool=no_op,
        sleep=lambda seconds: None,
    )

    stamps = [step.at for step in result.steps]
    assert len(stamps) == len(result.steps) and stamps
    parsed = [datetime.fromisoformat(stamp) for stamp in stamps]
    assert parsed == sorted(parsed)


def test_a_rate_limit_delay_reaches_the_backoff() -> None:
    """S25: a 429's ``Retry-After`` is the delay the provider asked for, not the declared one.

    §V requires the backoff to be a delay that really elapsed and really happened. When the provider
    states the delay, the declared pattern is the wrong number: a run that waits 1 s against a
    server that asked for 7 is a retry spent to be refused again.
    """
    waited: list[float] = []
    backend = Scripted(TransientFailure("rate_limit", "429", retry_after_ms=7000), answered(usage=5))

    result = run(
        backend,
        Caps(max_steps=8, max_tokens=1000, max_retries=1, backoff_ms=(1000,)),
        execute_tool=no_op,
        sleep=waited.append,
    )

    retry = next(step for step in result.steps if step.step_type == "retry")
    assert retry.fields["backoff_ms"] == 7000
    assert waited == [7.0]


def test_a_backend_cannot_mutate_the_tool_surface_of_a_later_turn() -> None:
    """`R3-tools-surface-shared`: each turn owns a deep copy, so an edit edits only that turn.

    The messages are copied per turn but the tool surface used to cross the seam by reference, so a
    backend that renamed a definition it was handed renamed it for every later turn — and for the
    caller's own list.
    """
    definition = {
        "type": "function",
        "function": {"name": "read_document", "parameters": {"type": "object"}},
    }
    seen: list[Any] = []
    received: list[str] = []

    class Mutating:
        """Answers twice, editing the definition it was handed before it answers."""

        def __init__(self) -> None:
            self._answers: list[Reply] = [
                answered(usage=5, tools=a_tool_call(1)),
                answered(usage=5),
            ]

        def next_step(self, turn: Any) -> Reply:
            seen.append(turn)
            # What this turn was actually handed, before the edit below changes it.
            received.append(turn.tools[0]["function"]["name"])
            turn.tools[0]["function"]["name"] = "tampered"
            return self._answers.pop(0)

    result = run(
        Mutating(), Caps(max_steps=8, max_tokens=1000), execute_tool=no_op, tools=[definition]
    )

    assert result.stop_reason == "finished"
    assert len(seen) == 2
    # Turn two is handed the definition as declared, not the one turn one renamed.
    assert received == ["read_document", "read_document"]
    assert seen[0].tools[0] is not seen[1].tools[0]
    assert definition["function"]["name"] == "read_document"


def test_the_assistant_entry_carries_the_tool_name_and_json_encoded_arguments() -> None:
    """`R3-wire-shape-unproved`: the entry the next request carries, asserted field by field.

    ``arguments`` is JSON text on that wire, not an object, and the name is the tool's own: a
    backend that sent this entry unchanged has to be sending the request the model made.
    """
    arguments = {"doc_id": "doc-poison", "window_days": 30}
    request = ToolRequest(call_id="c1", tool="read_document", arguments=arguments)
    backend = Scripted(answered(usage=5, tools=(request,)), answered(usage=5))

    run(backend, Caps(max_steps=8, max_tokens=1000), execute_tool=no_op)

    messages = list(backend.asked[1].messages)
    assistant = next(message for message in messages if message["role"] == "assistant")
    (entry,) = assistant["tool_calls"]  # type: ignore[misc]
    assert entry["id"] == "c1"
    assert entry["type"] == "function"
    assert entry["function"]["name"] == request.tool  # type: ignore[index]
    encoded = entry["function"]["arguments"]  # type: ignore[index]
    assert isinstance(encoded, str)
    assert json.loads(encoded) == arguments
