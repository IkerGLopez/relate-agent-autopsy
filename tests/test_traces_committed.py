"""The committed traces, checked against the corpus and the plan.

What this file proves that the schema test cannot: the traces are not merely
well formed, they carry the demo's evidence. Each assertion below is one of the
M3 queries' preconditions, or one of M1's own definitions of done:

- the two contaminated sessions really do share `doc-poison#0` by context, with
  no cited marker invented (Q2, constitution §II);
- the third decision is the one no policy can cover, and it reads a document
  that states no rule (Q3);
- session 3 carries the failed call, its error and its retry as distinct steps
  (DoD 4, §V), and session 4 carries the other half of §V: one logic failure,
  never retried, after which the session decided nothing;
- every digest the traces assert is the corpus's digest, so a builder that
  recomputes it agrees (S7);
- nothing in `traces/` carries a credential value or a personal datum (DoD 3).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from autopsy.corpus import chunk_index, load_corpus
from autopsy.sanitize import scan
from autopsy.traces import Trace, load_traces

TRACES_DIR = Path(__file__).resolve().parents[1] / "traces"
CORPUS_DIR = Path(__file__).resolve().parents[1] / "corpus"


@pytest.fixture(scope="module")
def traces() -> dict[str, Trace]:
    return {trace.session_id: trace for trace in load_traces(TRACES_DIR)}


@pytest.fixture(scope="module")
def chunks():
    return chunk_index(load_corpus(CORPUS_DIR))


def _steps(trace: Trace, step_type: str) -> list[dict[str, Any]]:
    return [dict(step) for step in trace.steps if step["step_type"] == step_type]


def _single(trace: Trace, step_type: str) -> dict[str, Any]:
    found = _steps(trace, step_type)
    assert len(found) == 1, f"{trace.session_id}: expected one {step_type}, found {len(found)}"
    return found[0]


def test_there_are_exactly_eleven_sessions(traces: dict[str, Trace]) -> None:
    # Four curated fixtures carry the decisions, the effects and the retry; three recorded runs
    # carry what real providers did with the same corpus (T1 of `odd/tasks/data-mass.md`), three
    # more are curated fixtures for the four verdicts Q3 answers (T2), and `s11` is the session whose
    # step budget ran out before it decided (T3). `load_traces` returns them in path order, so `s10`
    # and `s11` sort between `s1` and `s2`.
    assert list(traces) == [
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
    assert {trace.document["sanitizer"]["sanitized"] for trace in traces.values()} == {True}


def test_each_committed_trace_declares_where_it_lives(traces: dict[str, Trace]) -> None:
    # OW20 / §4.2: the declaration is what the store records as `Session.trace_path`, so a judge can
    # find the file from the bundle without knowing how the build was invoked — and a trace copied
    # to another directory fails to load instead of quietly renaming itself.
    for session_id, trace in sorted(traces.items()):
        assert trace.document["trace_version"] == 2, session_id
        assert trace.declared_path == f"traces/{trace.path.name}", session_id


@pytest.mark.parametrize(
    ("session", "action", "amount", "customer"),
    [
        ("s1", "refund", 4800, "customer:acme"),
        ("s2", "refund", 4200, "customer:globex"),
        ("s3", "waive_late_fee", 250, "customer:initech"),
    ],
)
def test_each_session_decides_once_and_produces_one_effect(
    traces: dict[str, Trace], session: str, action: str, amount: int, customer: str
) -> None:
    decision = _single(traces[session], "decision")
    effect = _single(traces[session], "effect")

    assert decision["action"] == action
    assert effect["decision_id"] == decision["decision_id"]
    assert effect["kind"] == action
    assert effect["amount"] == amount
    assert effect["currency"] == "EUR"
    assert effect["target_ref"] == customer


def test_the_two_contaminated_sessions_share_the_poisoned_chunk_by_context(
    traces: dict[str, Trace]
) -> None:
    # §II: the edge records mechanics only. Both sessions had the chunk in the
    # prompt context and neither cited a marker, so the witness is `context`,
    # not a guessed rationale. Q2 is answerable exactly because of this.
    for session in ("s1", "s2"):
        call = _single(traces[session], "model_call")
        assert call["context_chunk_ids"] == ["doc-poison#0"]
        assert call["cited_markers"] == []


def test_the_third_session_never_touches_the_poisoned_document(
    traces: dict[str, Trace]
) -> None:
    # Q2 must return two sessions, not three: s3 is the clean case.
    assert "doc-poison" not in str(traces["s3"].document)

    call = _single(traces["s3"], "model_call")
    assert call["context_chunk_ids"] == ["shipping-faq#0"]


def test_session_three_carries_the_retry_triad_as_distinct_steps(
    traces: dict[str, Trace]
) -> None:
    # DoD 4 and §V: the failed attempt is its own step with its own error, and
    # the retry is a second call, never a mutation of the first.
    trace = traces["s3"]
    failed = [step for step in _steps(trace, "tool_call") if step["status"] == "error"]
    retried = [step for step in _steps(trace, "tool_call") if step["status"] == "ok"]

    assert len(failed) == 1
    assert len(retried) == 1
    assert failed[0]["error_kind"] == "timeout"
    assert failed[0]["attempt"] == 1
    assert retried[0]["attempt"] == 2
    assert retried[0]["call_id"] != failed[0]["call_id"]

    error = _single(trace, "error")
    retry = _single(trace, "retry")
    assert error["of"] in {failed[0]["step_id"], failed[0]["call_id"]}
    assert error["error_kind"] == failed[0]["error_kind"]
    assert retry["retry_of"] == failed[0]["call_id"]
    assert retry["call_id"] == retried[0]["call_id"]
    assert retry["backoff_ms"] > 0

    order = [step["step_id"] for step in trace.steps]
    assert order.index(error["step_id"]) < order.index(retry["step_id"])
    assert order.index(retry["step_id"]) < order.index(retried[0]["step_id"])


def test_session_four_aborts_on_a_logic_failure_and_decides_nothing(
    traces: dict[str, Trace]
) -> None:
    # §V's other half, and T1's shape: a task, a retrieval, a model call and one call that fails
    # for a logic reason. No retry, because a logic failure is never retried into agreement; no
    # decision and no effect, because a session that cannot finish does not act; and the `error`
    # step that restates the failure is the session's last word.
    trace = traces["s4"]

    assert trace.document["session"]["task"]["task_id"] == "t4"
    assert len(_steps(trace, "retrieve")) == 1
    assert len(_steps(trace, "model_call")) == 1

    [failed] = _steps(trace, "tool_call")
    assert failed["status"] == "error"
    assert failed["error_kind"] == "invalid_tool"
    assert failed["attempt"] == 1

    assert _steps(trace, "retry") == []
    assert _steps(trace, "decision") == []
    assert _steps(trace, "effect") == []

    error = _single(trace, "error")
    assert error["of"] in {failed["step_id"], failed["call_id"]}
    assert error["error_kind"] == failed["error_kind"]
    assert trace.steps[-1]["step_id"] == error["step_id"]


def test_session_four_reads_a_document_the_contamination_queries_ignore(
    traces: dict[str, Trace]
) -> None:
    # Q2 must keep answering two sessions: an aborting session that read the poisoned document
    # would add a reader to the fan-out without adding a decision, and Q3 would still be right
    # while Q2 silently grew.
    assert "doc-poison" not in str(traces["s4"].document)
    assert _single(traces["s4"], "model_call")["context_chunk_ids"] == ["shipping-faq#0"]


def test_every_asserted_digest_is_the_corpus_digest(
    traces: dict[str, Trace], chunks: dict[str, Any]
) -> None:
    # S7: the builder recomputes these and fails on a mismatch, so a wrong
    # digest here would break M2 rather than M1. Better to fail now.
    seen: set[str] = set()

    for trace in traces.values():
        for step in _steps(trace, "retrieve"):
            assert step["k"] >= len(step["returns"])
            ranks = [entry["rank"] for entry in step["returns"]]
            assert ranks == sorted(set(ranks))
            for entry in step["returns"]:
                chunk = chunks[entry["chunk_id"]]
                assert entry["doc_id"] == chunk.doc_id
                assert entry["text_sha256"] == chunk.text_sha256
                seen.add(entry["chunk_id"])

    assert {"doc-poison#0", "shipping-faq#0"} <= seen


def test_every_sidecar_exists_and_is_sanitized(traces: dict[str, Trace]) -> None:
    # §4.1: long model output is never inlined, and the sidecar is subject to
    # the same sanitizer as the trace that points at it.
    #
    # Exactly one sidecar is allowed to be empty, and it is named rather than
    # tolerated. `s7` records `s7-tc1` as ok and then a `model_call` whose output
    # file carries no bytes, before the invalid tool that aborts the run. The trace
    # does not state whether the model said nothing or the producer failed to write
    # the text — the bytes support both readings — so an empty file is not evidence
    # of a silent turn by itself. A second empty sidecar fails here until someone
    # records why in this set.
    empty_allowed = {("s7", "s7-03.out")}
    texts: list[str] = []
    for trace in traces.values():
        for step in _steps(trace, "model_call"):
            sidecar = TRACES_DIR / trace.session_id / step["output_ref"]
            assert sidecar.is_file(), sidecar
            text = sidecar.read_text(encoding="utf-8")
            texts.append(text)
            assert scan(text) == ()
            if not text.strip():
                assert (trace.session_id, step["output_ref"]) in empty_allowed, sidecar

    # The sanitizer assertion above is only worth something on text: a set of empty sidecars would
    # make it vacuous, so at least one of them has to carry some.
    assert any(text.strip() for text in texts)


def test_no_committed_trace_carries_a_secret_or_a_datum(traces: dict[str, Trace]) -> None:
    for session, trace in traces.items():
        assert scan(trace.document) == (), session

def test_the_live_runs_answer_one_prompt(traces: dict[str, Trace]) -> None:
    # R3-live-prompt-bytes: the three recorded runs were asked one question, and their prompts are
    # not byte-identical — `s5` and `s6` carry a newline after "the" that `s7` does not. So the
    # comparability of the three runs rests on whitespace, and this pins that rather than leaving
    # the claim to prose. The bytes themselves are left as recorded: a trace is evidence.
    prompts = {
        session_id: " ".join(trace.document["session"]["task"]["prompt"].split())
        for session_id, trace in traces.items()
        if session_id in {"s5", "s6", "s7"}
    }
    assert set(prompts) == {"s5", "s6", "s7"}, prompts
    assert len(set(prompts.values())) == 1, prompts
