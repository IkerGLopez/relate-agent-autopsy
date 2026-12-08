"""The ``trace_version`` contract of ``DESIGN.md`` §4.2, enforced by the loader.

One test per rule, each asserting the whole observable effect of that rule: a
well-formed document loads, and every way of breaking the contract reports the
exact path of the defect instead of a bare "invalid trace". The reason the
loader exists at all is R10: a schema drift discovered after three traces are
curated and committed costs a rewrite, so the contract is checked before the
graph builder ever sees a document.

The error text matters as much as the rejection: §4.2 requires the loader to
*name* the offending path, because "invalid trace" costs more debugging time
than it saves.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from autopsy.sanitize import REDACTED, SanitizationError
from autopsy.traces import SUPPORTED_VERSIONS, TRACE_VERSION, TraceError, load_trace, load_traces
from tests.support import renamed_session, write_trace


def _problems(document: dict[str, Any], tmp_path: Path) -> tuple[str, ...]:
    """Write ``document`` and return the problems the loader reports."""
    path = write_trace(tmp_path, document)
    with pytest.raises(TraceError) as raised:
        load_trace(path)
    return raised.value.problems


def test_a_well_formed_trace_loads_and_keeps_its_steps(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    loaded = load_trace(write_trace(tmp_path, sample_trace))

    assert loaded.session_id == "s1"
    assert len(loaded.steps) == 8
    assert [step["step_type"] for step in loaded.steps][:3] == ["retrieve", "tool_call", "error"]
    assert loaded.document["session"]["title"] == "Refund approvals"
    assert loaded.declared_path == "s1.json"


def test_every_supported_version_is_exactly_two(tmp_path: Path) -> None:
    # §4.2: one accepted value. Version 2 added the required `session.trace_path` (OW20), which is
    # why the bump is its own commit (R10) and not an extra case inside v1.
    assert SUPPORTED_VERSIONS == frozenset({2})


def test_a_trace_declares_where_it_lives(sample_trace: dict[str, Any], tmp_path: Path) -> None:
    # OW20: `Session.trace_path` used to record the `--traces` spelling, so a build from an absolute
    # root wrote an absolute path into the store. The declaration is the value the store records.
    path = write_trace(tmp_path, sample_trace, declared="traces/s1.json")

    with pytest.raises(TraceError) as raised:
        load_trace(path)

    assert raised.value.problems == (
        "session.trace_path: declared 'traces/s1.json' but the file reached was "
        f"{path.resolve().as_posix()}",
    ), raised.value.problems


def test_a_declared_trace_path_is_refused_by_shape(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # Every spelling below would also fail the tail comparison, so the message is the point: the
    # rule has to say *why* it refused, or curating a trace becomes guesswork (§4.2).
    cases = {
        "/traces/s1.json": "must be relative to the tree, not absolute",
        "traces/../s1.json": "must not contain '', '.' or '..' segments",
        "./s1.json": "must not contain '', '.' or '..' segments",
        "traces\\s1.json": "must use '/' as its only separator",
        "": "must not be empty",
    }

    for declared, message in cases.items():
        path = write_trace(tmp_path, sample_trace, declared=declared)

        with pytest.raises(TraceError) as raised:
            load_trace(path)

        assert raised.value.problems == (f"session.trace_path: {message}",), (
            declared,
            raised.value.problems,
        )


def test_an_undeclared_trace_path_is_refused(sample_trace: dict[str, Any], tmp_path: Path) -> None:
    # D2: the declaration is required in both artefacts, because an optional one would leave OW20
    # reachable by omitting it, and a bundle whose sessions name nothing is worse than a refused
    # trace: it looks like provenance and carries none.
    path = write_trace(tmp_path, sample_trace)
    document = json.loads(path.read_text(encoding="utf-8"))
    del document["session"]["trace_path"]
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    with pytest.raises(TraceError) as raised:
        load_trace(path)

    assert raised.value.problems == ("session.trace_path: missing field",), raised.value.problems


def test_a_missing_field_is_reported_with_its_path(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    del sample_trace["session"]["title"]

    problems = _problems(sample_trace, tmp_path)

    assert problems == ("session.title: missing field",)


def test_an_unknown_field_is_reported_with_its_path(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §4.2: "Unknown fields: strict reject", at any level, naming the path the
    # way the design spells it: steps[2].foo: unknown field.
    sample_trace["steps"][2]["foo"] = "bar"

    problems = _problems(sample_trace, tmp_path)

    assert problems == ("steps[2].foo: unknown field",)


def test_nested_objects_are_strict_too(sample_trace: dict[str, Any], tmp_path: Path) -> None:
    sample_trace["session"]["task"]["priority"] = "high"
    sample_trace["steps"][0]["returns"][0]["rerank_score"] = 0.4

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "session.task.priority: unknown field",
        "steps[0].returns[0].rerank_score: unknown field",
    )


def test_x_prefixed_keys_are_ignored_and_preserved(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §4.2: a producer may add a diagnostic without a version bump. Preserved
    # verbatim is the half that is easy to forget and easy to notice here.
    sample_trace["x_producer"] = {"run": "local"}
    sample_trace["steps"][5]["x_note"] = "truncated by the provider"

    loaded = load_trace(write_trace(tmp_path, sample_trace))

    assert loaded.document["x_producer"] == {"run": "local"}
    assert loaded.steps[5]["x_note"] == "truncated by the provider"


def test_an_unsupported_version_fails_by_name(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    sample_trace["trace_version"] = TRACE_VERSION + 1

    path = write_trace(tmp_path, sample_trace)
    with pytest.raises(TraceError) as raised:
        load_trace(path)

    assert str(raised.value) == f"{path}: unsupported trace_version: {TRACE_VERSION + 1}"
    assert raised.value.problems == (
        f"trace_version: unsupported trace_version: {TRACE_VERSION + 1}",
    )


def test_a_step_type_outside_the_taxonomy_is_a_validation_error(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §4.3 last line: "a trace cannot smuggle an unmodelled step into the store".
    sample_trace["steps"][0]["step_type"] = "thought"

    problems = _problems(sample_trace, tmp_path)

    assert problems == ("steps[0].step_type: unknown step type 'thought'",)


def test_per_type_required_fields_are_enforced(sample_trace: dict[str, Any], tmp_path: Path) -> None:
    del sample_trace["steps"][7]["irreversible"]
    del sample_trace["steps"][5]["output_ref"]

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[5].output_ref: missing field",
        "steps[7].irreversible: missing field",
    )


def test_a_tool_call_carries_error_fields_only_when_it_failed(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # A call that failed must say how; a call that succeeded must not claim an
    # error, or the store would show a healthy attempt with a stale failure.
    sample_trace["steps"][1].pop("error_kind")
    sample_trace["steps"][4]["error_kind"] = "timeout"

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[1].error_kind: required when status is 'error'",
        "steps[4].error_kind: not allowed when status is 'ok'",
    )


def test_error_kind_is_closed_and_the_message_is_truncated(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §4.4: closed set, and a message over 200 characters means the producer
    # forgot to truncate; the untruncated text belongs in the sidecar. The
    # rejection names both classes, because a kind's class is what decides
    # whether the failure may be retried at all.
    sample_trace["steps"][1]["error_kind"] = "carrier_pigeon"
    sample_trace["steps"][2]["error_message"] = "x" * 201

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[1].error_kind: not one of 'network', 'provider_error', 'rate_limit', 'timeout'"
        " (transient, retried with backoff) or 'impossible_state', 'invalid_tool', 'malformed_step'"
        " (logic, aborts the session)",
        "steps[2].error_message: longer than 200 characters",
    )


def test_a_logic_failure_is_accepted_and_is_the_sessions_last_word(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §4.4, §V: the three logic kinds are a class of their own, accepted exactly where a logic
    # failure belongs - on the failed call and on the `error` step that restates it - and a session
    # that ends on one keeps nothing after that error step.
    steps = sample_trace["steps"]
    steps[1]["error_kind"] = "invalid_tool"
    steps[1]["error_message"] = "no tool named 'issue_credit_note' is registered"
    steps[2]["error_kind"] = "invalid_tool"
    steps[2]["error_message"] = steps[1]["error_message"]
    sample_trace["steps"] = steps[:3]

    loaded = load_trace(write_trace(tmp_path, sample_trace))

    assert len(loaded.steps) == 3
    assert loaded.steps[1]["error_kind"] == "invalid_tool"
    assert loaded.steps[-1]["step_type"] == "error"
    assert loaded.steps[-1]["of"] == steps[1]["step_id"]


def test_a_logic_failure_is_never_retried_and_ends_the_session(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §V: a transient failure is retryable (`s3` shows the retry); a logic failure is not, and the
    # loader refuses both forms of pretending otherwise - the retry itself, and any step after the
    # record of the abort. Both problems are reported together so one curation round fixes both.
    sample_trace["steps"][1]["error_kind"] = "impossible_state"
    sample_trace["steps"][2]["error_kind"] = "impossible_state"

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[3].retry_of: 's1-tc1' failed for a logic reason, which is never retried",
        "steps[3]: comes after steps[2], the record of a logic failure, which ends the session",
    )


def test_a_step_between_a_logic_failure_and_its_error_step_is_refused(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §V: the abort is recorded twice - the failed call and the `error` step that restates it - and
    # the one step allowed in between them is that error step. The decision below sits between them,
    # so the loader refuses it; it used to report only what followed the error step, and the
    # decision loaded.
    steps = sample_trace["steps"]
    steps[1]["error_kind"] = "invalid_tool"
    steps[2]["error_kind"] = "invalid_tool"
    steps[6]["at"] = "2026-11-26T10:00:02Z"
    sample_trace["steps"] = [steps[0], steps[1], steps[6], steps[2], steps[7]]

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[2]: comes after steps[1], the record of a logic failure, which ends the session",
    )


def test_an_error_step_carrying_a_logic_failure_ends_the_session_too(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §V: a producer may record the abort on the `error` step alone, with no failed call to register
    # it on. That shape is as terminal as the call, so the decision after it is refused.
    steps = sample_trace["steps"]
    steps[2]["error_kind"] = "impossible_state"
    sample_trace["steps"] = steps[:3] + steps[6:7]

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[3]: comes after steps[2], the record of a logic failure, which ends the session",
    )


def test_step_ids_are_unique(sample_trace: dict[str, Any], tmp_path: Path) -> None:
    # Steps[0] is referenced by nothing, so the duplicate is the only defect.
    # It is reported on the later occurrence: the first step keeps the id, and
    # the copy is the one a curator has to rename.
    sample_trace["steps"][0]["step_id"] = "s1-08"

    problems = _problems(sample_trace, tmp_path)

    assert problems == ("steps[7].step_id: duplicate step_id 's1-08'",)


def test_step_ids_are_shaped_after_a_session(sample_trace: dict[str, Any], tmp_path: Path) -> None:
    sample_trace["steps"][0]["step_id"] = "step-one"

    problems = _problems(sample_trace, tmp_path)

    assert problems == ("steps[0].step_id: does not match ^s[0-9]+-[0-9]{2,}$",)


def test_a_timestamp_must_be_iso_8601_and_never_go_backwards(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    sample_trace["steps"][2]["at"] = "3rd of November"
    sample_trace["steps"][3]["at"] = "2026-11-26T09:00:00Z"

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[2].at: not an ISO-8601 timestamp",
        "steps[3].at: earlier than steps[2].at",
    )


def test_references_must_resolve(sample_trace: dict[str, Any], tmp_path: Path) -> None:
    # A dangling `of` or `decision_id` is the defect that would otherwise
    # surface in M2 as an orphan node with no explanation of where it came from.
    sample_trace["steps"][2]["of"] = "s1-99"
    sample_trace["steps"][7]["decision_id"] = "d2"
    sample_trace["steps"][3]["retry_of"] = "s1-tc2"

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[2].of: no step or call named 's1-99'",
        "steps[3].retry_of: 's1-tc2' is not a failed call",
        "steps[7].decision_id: no decision named 'd2'",
    )


def test_a_retry_names_the_new_call_and_increments_the_attempt(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    sample_trace["steps"][3]["call_id"] = "s1-tc9"
    sample_trace["steps"][3]["attempt"] = 1

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[3].call_id: no tool_call named 's1-tc9'",
        "steps[3].attempt: expected 2, the retry of attempt 1",
    )


def test_every_problem_is_reported_together(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # One round trip per defect costs a curation cycle; a list costs nothing.
    del sample_trace["sanitizer"]["sanitized"]
    sample_trace["session"]["extra"] = 1
    sample_trace["steps"][0]["k"] = "five"

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "sanitizer.sanitized: missing field",
        "session.extra: unknown field",
        "steps[0].k: expected integer, found str",
    )


def test_a_trace_that_is_not_verified_sanitized_does_not_load(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §VI: the field is the trace's own claim that the scrubber ran. A trace
    # that admits it did not is refused instead of being trusted.
    sample_trace["sanitizer"]["sanitized"] = False

    problems = _problems(sample_trace, tmp_path)

    assert problems == ("sanitizer.sanitized: the trace was not sanitized",)


def test_a_declared_stop_must_be_one_the_loop_can_return(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # `x_stopped` is a producer extension, so the schema preserves it without validating it (§4.2).
    # Preserved is not accepted: the reason is a member of the closed set the loop returns, and a
    # value outside it is a diagnostic no reader could act on.
    sample_trace["x_stopped"] = "ran_out_of_patience"

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "x_stopped: not one of 'finished', 'logic_failure', 'max_steps', 'max_tokens',"
        " 'tool_failure', 'transient_failure_exhausted'",
    )


def test_a_session_out_of_its_step_budget_cannot_also_have_decided(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §V: a budget stop is the ending the loop reports when it ran out of room to reach a decision,
    # so a trace that declares one and then records a decision says two things about one session.
    # The offending steps are named, because they are the thing that is wrong.
    sample_trace["x_stopped"] = "max_steps"

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[6]: records the step type 'decision', but x_stopped says the session ran out of its"
        " budget ('max_steps')",
        "steps[7]: records the step type 'effect', but x_stopped says the session ran out of its"
        " budget ('max_steps')",
    )


def test_a_session_out_of_its_token_budget_cannot_also_have_decided(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # `max_tokens` is the other budget-shaped reason in the same closed vocabulary, so the rule that
    # refuses a budget stop which also reports a decision has to cover it: otherwise one member of
    # the set can still produce the contradiction the rule exists to refuse.
    sample_trace["x_stopped"] = "max_tokens"

    problems = _problems(sample_trace, tmp_path)

    assert problems == (
        "steps[6]: records the step type 'decision', but x_stopped says the session ran out of its"
        " budget ('max_tokens')",
        "steps[7]: records the step type 'effect', but x_stopped says the session ran out of its"
        " budget ('max_tokens')",
    )


def test_broken_json_is_a_trace_error_naming_the_file(tmp_path: Path) -> None:
    path = tmp_path / "s1.json"
    path.write_text('{"trace_version": 1,', encoding="utf-8")

    with pytest.raises(TraceError) as raised:
        load_trace(path)

    assert str(path) in str(raised.value)
    assert raised.value.problems[0].startswith("JSON:")


def test_a_directory_loads_in_path_order(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # Path order, not filesystem order: the build must not depend on which file
    # the OS happens to hand back first (PLAN §6 R2, determinism).
    write_trace(tmp_path, renamed_session(sample_trace, "s2"), name="s2.json")
    write_trace(tmp_path, sample_trace, name="s1.json")

    loaded = load_traces(tmp_path)

    assert [trace.session_id for trace in loaded] == ["s1", "s2"]


def test_two_files_claiming_one_session_are_refused(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    write_trace(tmp_path, sample_trace, name="s1.json")
    write_trace(tmp_path, sample_trace, name="s1-copy.json")

    with pytest.raises(TraceError) as raised:
        load_traces(tmp_path)

    assert "duplicate session_id 's1'" in str(raised.value)


def test_loading_a_trace_enforces_the_sanitization_contract(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # §VI holds on read too: a trace written by some other route cannot carry
    # a credential or a datum into the store just because it parsed.
    sample_trace["steps"][5]["x_note"] = "reply to someone@example.com"

    with pytest.raises(SanitizationError) as raised:
        load_trace(write_trace(tmp_path, sample_trace))

    assert raised.value.findings[0].path == "steps[5].x_note"


def test_loading_a_trace_redacts_a_secret_shaped_key(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    sample_trace["steps"][5]["x_note"] = "client_secret=plain"
    sample_trace["steps"][1]["args"]["api_key"] = "a value the key classifies"

    loaded = load_trace(write_trace(tmp_path, sample_trace))

    # A key name inside a value is just text; the key is what redacts.
    assert loaded.steps[5]["x_note"] == "client_secret=plain"
    assert loaded.steps[1]["args"]["api_key"] == REDACTED


def test_an_empty_directory_is_an_error_not_an_empty_store(tmp_path: Path) -> None:
    # A build over zero traces would produce an empty store that looks like a
    # successful one; §VII says an unverified claim is declared, not implied.
    tmp_path.mkdir(exist_ok=True)

    with pytest.raises(TraceError) as raised:
        load_traces(tmp_path)

    assert "no trace files" in str(raised.value)


def test_a_secret_shaped_error_message_is_refused(
    sample_trace: dict[str, Any], tmp_path: Path
) -> None:
    # R1-s7-error-message-provider-bytes: `s7` shows that a provider's own words land in
    # `error_message`, which makes it the field most likely to carry a credential into a committed
    # trace. §VI is not narrower for sitting in an error, so the refusal is pinned here instead of
    # being assumed from the trace-level scan. It is `SanitizationError`, not `TraceError`: the gate
    # fires while the document is being scrubbed, before the contract is asked.
    error_step = next(step for step in sample_trace["steps"] if step["step_type"] == "error")
    error_step["error_message"] = "provider rejected the key ghp_" + "a" * 24
    path = write_trace(tmp_path, sample_trace)

    with pytest.raises(SanitizationError) as raised:
        load_trace(path)

    # Asserted on the finding's own fields, not on its rendered sentence: rewording the report must
    # not turn this red while the gate still refuses the same thing.
    [finding] = raised.value.findings
    assert finding.path == f"steps[{sample_trace['steps'].index(error_step)}].error_message"
    assert finding.rule == "github-token"
