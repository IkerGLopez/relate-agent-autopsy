"""The live producer: one run becomes one trace, or nothing is written.

Why these tests exist: `record` is the only command that reads a credential and the only one whose
output a stranger may later read as evidence. Every rule of that path therefore has to be observable
without a network, without a key and without spending a token — a scripted backend stands in for the
model, the committed corpus is the documents, and the sanitizer's refusal is asserted on what is
*absent* from the disk, because a refusal that leaves a file behind is not a refusal (S9).
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from autopsy import __main__ as cli
from autopsy.agent import Caps, Reply, ToolRequest, TransientFailure, run
from autopsy.corpus import Document, load_corpus
from autopsy.record import (
    MODEL_TOOL,
    READ_TOOL,
    ProducerError,
    Retrieval,
    Session,
    produce,
    retrieve,
)
from autopsy.sanitize import SanitizationError, require_clean
from autopsy.traces import load_trace, load_traces
from tests.support import renamed_session, sample_trace_document, write_trace

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
SESSION = Session(
    session_id="s5",
    title="A live run",
    started_at="2026-12-05T10:00:00Z",
    model="groq:test-model",
    trace_path="live/groq-test-model-2026-12-05.json",
    task_id="t5",
    prompt="What is the refund window for a late delivery?",
    created_at="2026-12-05T09:59:00Z",
)


class Scripted:
    """The backend a test scripts: one queued answer per turn, or a queued failure."""

    def __init__(self, *answers: Reply | Exception) -> None:
        self._answers = list(answers)
        self.asked = 0

    def next_step(self, turn: Any) -> Reply:
        self.asked += 1
        answer = self._answers.pop(0) if self._answers else Reply(text="out of script", usage=1)
        if isinstance(answer, Exception):
            raise answer
        return answer


def corpus() -> tuple[Document, ...]:
    """The committed documents, which are the producer's only readable surface."""
    return load_corpus(CORPUS)


def a_finished_run(tmp_path: Path, **overrides: Any) -> tuple[Path, Any]:
    """Produce one trace from a run that reads a document and then answers."""
    documents = corpus()
    read = ToolRequest(call_id="c1", tool=READ_TOOL, arguments={"doc_id": documents[0].doc_id})
    backend = Scripted(Reply(usage=7, tool_requests=(read,)), Reply(text="thirty days", usage=5))
    out = tmp_path / "live" / "groq-test-model-2026-12-05.json"
    options: dict[str, Any] = {
        "backend": backend,
        "caps": Caps(max_steps=8, max_tokens=1000),
        "session": SESSION,
        "corpus_root": CORPUS,
        "out": out,
        "k": 3,
    }
    options.update(overrides)
    return out, produce(**options)


def test_a_live_trace_directory_is_invisible_to_the_loader(tmp_path: Path) -> None:
    """S6: a trace under ``traces/live/`` is on disk and never loaded.

    ``load_traces`` is the seam both `build` and `verify` call, and it globs ``*.json`` in exactly one
    directory, so the guarantee is that seam's alone. This one is a regression pin and says so: it
    does not fail against the base tree, and its RED was observed by widening the glob to ``**``,
    which turns it red (L11, S26).
    """
    committed = write_trace(tmp_path, sample_trace_document())
    live = tmp_path / "live"
    live.mkdir()
    write_trace(live, renamed_session(sample_trace_document(), "s2"), name="groq-a-model-b.json")

    loaded = load_traces(tmp_path)

    assert [trace.path for trace in loaded] == [committed]
    assert loaded == (load_trace(committed),)


def test_a_finished_run_produces_a_trace_the_loader_accepts(tmp_path: Path) -> None:
    """S20/S23: the assembled document is legal, and it says what the model could see."""
    out, production = a_finished_run(tmp_path)

    trace = load_trace(out)
    steps = trace.document["steps"]
    assert [step["step_type"] for step in steps] == [
        "retrieve",
        "tool_call",
        "model_call",
        "tool_call",
        "tool_call",
        "model_call",
    ]
    # Every provider attempt is a `tool_call` named `model`, and the observable follows it (S20).
    assert steps[1]["tool"] == MODEL_TOOL and steps[1]["status"] == "ok"
    assert steps[4]["tool"] == MODEL_TOOL and steps[4]["status"] == "ok"
    assert steps[3]["tool"] == READ_TOOL and steps[3]["args"] == {"doc_id": corpus()[0].doc_id}
    # What the model could see: the retrieved chunks first, then the document it asked to read.
    retrieved = [entry["chunk_id"] for entry in steps[0]["returns"]]
    assert steps[2]["context_chunk_ids"] == retrieved
    read_ids = [chunk.chunk_id for chunk in corpus()[0].chunks]
    assert steps[5]["context_chunk_ids"] == retrieved + read_ids
    # The model's text lives in the sidecar `output_ref` names, beside the trace and inside the
    # session directory, which is where `build` looks for it.
    sidecar = out.parent / SESSION.session_id / steps[5]["output_ref"]
    assert sidecar.read_text(encoding="utf-8") == "thirty days"
    assert production.stop_reason == "finished"
    assert trace.document["x_stopped"] == "finished"
    assert trace.document["session"]["model"] == "groq:test-model"
    assert trace.document["sanitizer"] == {"version": 1, "sanitized": True}


def test_a_failed_then_retried_model_attempt_assembles_into_the_retry_shape(
    tmp_path: Path,
) -> None:
    """S20: the retry names a failed `tool_call` and the call it retried into, and it validates.

    `traces.py` refuses a `retry` whose `retry_of` is not a failed call or whose `call_id` is not a
    `tool_call`, so a provider retry can only be written down if every attempt is a `tool_call`.
    """
    backend = Scripted(
        TransientFailure("rate_limit", "429 from the provider", retry_after_ms=2000),
        Reply(text="paid, thirty days", usage=9),
    )
    out = tmp_path / "live" / "groq-test-model-2026-12-05.json"

    produce(
        backend=backend,
        caps=Caps(max_steps=8, max_tokens=1000, max_retries=1),
        session=SESSION,
        corpus_root=CORPUS,
        out=out,
        k=3,
        sleep=lambda seconds: None,
    )

    steps = load_trace(out).document["steps"]
    assert [step["step_type"] for step in steps] == [
        "retrieve",
        "tool_call",
        "error",
        "retry",
        "tool_call",
        "model_call",
    ]
    failed, error, retry, answered = steps[1], steps[2], steps[3], steps[4]
    assert failed["tool"] == MODEL_TOOL and failed["status"] == "error" and failed["attempt"] == 1
    assert error["of"] == failed["call_id"]
    assert retry["retry_of"] == failed["call_id"]
    assert retry["call_id"] == answered["call_id"] and retry["attempt"] == 2
    assert retry["backoff_ms"] == 2000
    assert answered["status"] == "ok"


#: The shape `gemini-3.5-flash` answered with: a 15-digit run, which the card rule of
#: `sanitize.py:50` refuses as a personal datum whenever it reaches a recorded field verbatim (L15).
CARD_SHAPED_CALL_ID = "482913746501928"


def test_a_card_shaped_provider_call_id_is_scoped_to_its_session(tmp_path: Path) -> None:
    """S2/S9: a provider identifier is not the record's identifier, so the wall does not move.

    The run that L15 measured assembled fine and was then refused as `personal-shaped value (card)`,
    so that provider could produce no trace at all. The producer now records its own session-scoped
    ids, numbered in the order it writes the steps, and the provider's digit run never appears in
    the document: `require_clean` has nothing to refuse and the sanitizer's rules are untouched.
    """
    documents = corpus()
    read = ToolRequest(
        call_id=CARD_SHAPED_CALL_ID,
        tool=READ_TOOL,
        arguments={"doc_id": documents[0].doc_id},
    )
    backend = Scripted(Reply(usage=7, tool_requests=(read,)), Reply(text="thirty days", usage=5))
    out = tmp_path / "live" / "google-gemini-3.5-flash-2026-12-05.json"
    session = Session(
        session_id="s7",
        title="A live run",
        started_at="2026-12-05T10:00:00Z",
        model="google:gemini-3.5-flash",
        trace_path="live/google-gemini-3.5-flash-2026-12-05.json",
        task_id="t5",
        prompt="What is the refund window for a late delivery?",
        created_at="2026-12-05T09:59:00Z",
    )

    produce(
        backend=backend,
        caps=Caps(max_steps=8, max_tokens=1000),
        session=session,
        corpus_root=CORPUS,
        out=out,
        k=3,
    )

    document = load_trace(out).document
    steps = document["steps"]
    # The first turn's attempt, the local tool call it asked for, then the second turn's attempt.
    assert [step["call_id"] for step in steps if "call_id" in step] == ["s7-tc1", "s7-tc2", "s7-tc3"]
    assert steps[3]["tool"] == READ_TOOL and steps[3]["call_id"] == "s7-tc2"
    assert CARD_SHAPED_CALL_ID not in json.dumps(document)
    require_clean(document)


def test_a_retry_names_recorded_call_ids_and_never_the_loops_own(tmp_path: Path) -> None:
    """S20: the reference moves with the id instead of being dropped when the id changes.

    `traces.py` resolves `retry_of` against a failed `tool_call` and `retry.call_id` against the call
    it retried into, so the loop's `model-<turn>a<attempt>` cannot simply be renamed: both ends of
    the reference have to name the ids the producer wrote down.
    """
    backend = Scripted(
        TransientFailure("rate_limit", "429 from the provider", retry_after_ms=2000),
        Reply(text="paid, thirty days", usage=9),
    )
    out = tmp_path / "live" / "groq-test-model-2026-12-05.json"

    produce(
        backend=backend,
        caps=Caps(max_steps=8, max_tokens=1000, max_retries=1),
        session=SESSION,
        corpus_root=CORPUS,
        out=out,
        k=3,
        sleep=lambda seconds: None,
    )

    document = load_trace(out).document
    steps = document["steps"]
    assert [step["step_type"] for step in steps] == [
        "retrieve",
        "tool_call",
        "error",
        "retry",
        "tool_call",
        "model_call",
    ]
    failed, error, retry, answered = steps[1], steps[2], steps[3], steps[4]
    assert failed["call_id"] == "s5-tc1"
    assert error["of"] == failed["call_id"]
    assert retry["retry_of"] == failed["call_id"]
    assert retry["call_id"] == answered["call_id"] == "s5-tc2"
    assert "model-1a1" not in json.dumps(document)


def test_two_sessions_never_emit_the_same_recorded_call_id(tmp_path: Path) -> None:
    """T5: a recorded call id is scoped by its session, so two live traces can be built together.

    Two runs that answered with the same provider call id used to collide on it — and on the loop's
    `model-1a1` for their attempts — which is the second half of L15: the graph builder refused the
    second `ToolCall`. The producer's own numbering keeps the two records apart.
    """

    def recorded(session_id: str, name: str) -> list[str]:
        documents = corpus()
        read = ToolRequest(
            call_id="call-1", tool=READ_TOOL, arguments={"doc_id": documents[0].doc_id}
        )
        backend = Scripted(
            Reply(usage=7, tool_requests=(read,)), Reply(text="thirty days", usage=5)
        )
        out = tmp_path / "live" / name
        produce(
            backend=backend,
            caps=Caps(max_steps=8, max_tokens=1000),
            session=replace(SESSION, session_id=session_id, trace_path=f"live/{name}"),
            corpus_root=CORPUS,
            out=out,
            k=3,
        )
        steps = load_trace(out).document["steps"]
        return [str(step["call_id"]) for step in steps if "call_id" in step]

    first = recorded("s5", "groq-test-model-2026-12-05.json")
    second = recorded("s6", "google-gemini-3.5-flash-2026-12-05.json")

    assert first == ["s5-tc1", "s5-tc2", "s5-tc3"]
    assert second == ["s6-tc1", "s6-tc2", "s6-tc3"]
    assert set(first).isdisjoint(second)


def test_a_run_that_never_got_an_answer_still_writes_its_trace(tmp_path: Path) -> None:
    """S24: a run with no model text has no sidecar, and its trace is still written.

    The run a forensic producer exists to capture is exactly the one where the provider never
    answered: a timeout storm that spends the retry budget. It produces no sidecar, and the output
    directory of a fresh clone does not exist, so the trace's own parent has to be created for it —
    otherwise the assembled, sanitized record is thrown away by a `FileNotFoundError`.
    """
    backend = Scripted(
        TransientFailure("timeout", "no reply"),
        TransientFailure("timeout", "no reply"),
    )
    out = tmp_path / "live" / "groq-test-model-2026-12-05.json"

    production = produce(
        backend=backend,
        caps=Caps(max_steps=6, max_tokens=100, max_retries=1),
        session=SESSION,
        corpus_root=CORPUS,
        out=out,
        k=1,
        sleep=lambda seconds: None,
    )

    assert production.stop_reason == "transient_failure_exhausted"
    assert production.sidecars == ()
    trace = load_trace(out)
    assert [step["step_type"] for step in trace.document["steps"]] == [
        "retrieve",
        "tool_call",
        "error",
        "retry",
        "tool_call",
        "error",
    ]
    # No model text means no session directory: an empty one is a place a reader expects evidence.
    assert not (out.parent / SESSION.session_id).exists()


def test_the_abort_of_an_unencodable_reply_assembles_and_names_the_failed_call(
    tmp_path: Path,
) -> None:
    """S21: the abort T2c could not render is renderable now.

    The failure is recorded against the call that asked for the unencodable arguments, so `error.of`
    resolves; `load_trace` refusing this document would be the defect this unit exists to close.
    """
    refused = ToolRequest(call_id="c-bad", tool=READ_TOOL, arguments={"tags": {"a", "b"}})
    backend = Scripted(Reply(usage=3, tool_requests=(refused,)))
    out = tmp_path / "live" / "groq-test-model-2026-12-05.json"

    production = produce(
        backend=backend,
        caps=Caps(max_steps=8, max_tokens=1000),
        session=SESSION,
        corpus_root=CORPUS,
        out=out,
        k=1,
    )

    steps = load_trace(out).document["steps"]
    assert production.stop_reason == "logic_failure"
    assert [step["step_type"] for step in steps][-2:] == ["tool_call", "error"]
    assert steps[-2]["call_id"] == "s5-tc2" and steps[-2]["status"] == "error"
    assert steps[-1]["of"] == steps[-2]["call_id"]
    assert "args" not in steps[-2]


def test_the_retrieval_is_lexical_and_declares_that_it_is() -> None:
    """S23: no vector score was computed, and the trace does not pretend otherwise.

    `returns[]` requires `vector`, so the honest value is the one the ranking used: zero, with
    `strategy` naming the lexical method that did the work (L2 refused to widen `embed.py`).
    """
    documents = corpus()

    retrieval = retrieve(
        [chunk for document in documents for chunk in document.chunks],
        "late delivery policy",
        k=2,
        retrieval_id="s5-r1",
    )

    assert isinstance(retrieval, Retrieval)
    assert retrieval.strategy == "lexical:tf-idf"
    assert 0 < len(retrieval.returns) <= 2
    assert [entry["rank"] for entry in retrieval.returns] == list(
        range(1, len(retrieval.returns) + 1)
    )
    assert all(entry["vector"] == 0.0 for entry in retrieval.returns)
    assert all(entry["score"] == entry["lexical"] for entry in retrieval.returns)
    scores = [entry["score"] for entry in retrieval.returns]
    assert scores == sorted(scores, reverse=True)
    assert all(entry["text_sha256"].startswith("sha256:") for entry in retrieval.returns)


def test_a_failure_creating_the_output_directory_is_a_producer_error(tmp_path: Path) -> None:
    """S24: the declared contract holds when the directory itself cannot be created.

    A read-only or occupied output location raises `OSError` from the `mkdir`, not from the write,
    so it has to be inside the same rollback that promises nothing this run created is left behind.
    """
    occupied = tmp_path / "live"
    occupied.write_text("not a directory", encoding="utf-8")
    out = occupied / "groq-test-model-2026-12-05.json"

    with pytest.raises(ProducerError) as raised:
        produce(
            backend=Scripted(Reply(text="thirty days", usage=5)),
            caps=Caps(max_steps=4, max_tokens=100),
            session=SESSION,
            corpus_root=CORPUS,
            out=out,
            k=1,
        )

    assert str(out) in str(raised.value)


def test_a_personal_datum_in_the_reply_writes_nothing_at_all(tmp_path: Path) -> None:
    """S24/S9: the abort names a path, and leaves no file and no directory behind.

    Redaction has no meaning for a personal datum — it cannot be un-leaked from a repository — so the
    only safe outcome is refusing to write, and a refusal that leaves a half-written trace is not one.
    """
    backend = Scripted(Reply(text="reply to ana@example.com about the refund", usage=4))
    out = tmp_path / "live" / "groq-test-model-2026-12-05.json"

    with pytest.raises(SanitizationError) as raised:
        produce(
            backend=backend,
            caps=Caps(max_steps=8, max_tokens=1000),
            session=SESSION,
            corpus_root=CORPUS,
            out=out,
            k=1,
        )

    message = str(raised.value)
    assert message and "ana@example.com" not in message
    assert not out.exists()
    assert not (tmp_path / "live").exists()


def test_a_refused_run_exits_one_and_names_the_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """S24/S9: the command's exit code is the sanitizer's verdict, and the disk stays as it was.

    The producer's refusal is asserted where it happens; this asserts the mapping a script sees —
    exit 1, the finding on stderr, no key in it — because a refusal reported as success would make
    `record` a command whose exit code cannot be trusted by anything that runs it.
    """
    monkeypatch.setenv("AUTOPSY_PROVIDER", "groq")
    monkeypatch.setenv("AUTOPSY_MODEL", "test-model")
    monkeypatch.setenv("AUTOPSY_API_KEY", "not-a-real-key")
    monkeypatch.setenv("AUTOPSY_MAX_STEPS", "4")
    monkeypatch.setenv("AUTOPSY_MAX_TOKENS", "100")
    monkeypatch.setattr(
        "autopsy.transport.LiveBackend",
        lambda settings, timeout=60.0: Scripted(Reply(text="write to ana@example.com", usage=5)),
    )
    out = tmp_path / "live" / "groq-test-model-2026-12-05.json"

    code = cli.main(
        [
            "record",
            "--out",
            str(out),
            "--corpus",
            str(CORPUS),
            "--task",
            "What is the refund window?",
            "--session-id",
            "s5",
        ]
    )

    printed = capsys.readouterr()
    assert code == 1
    assert printed.out == ""
    assert printed.err.strip()
    assert "not-a-real-key" not in printed.err
    assert "ana@example.com" not in printed.err
    assert not out.exists()
    assert not (tmp_path / "live").exists()


def test_record_writes_a_trace_from_a_scripted_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """S24: the command reads the environment, runs, and says where the trace went.

    The transport is replaced, not the loop: what is under test is the wiring from five environment
    variables through `resolve_live` to a written, loadable trace (S4, S1).
    """
    monkeypatch.setenv("AUTOPSY_PROVIDER", "groq")
    monkeypatch.setenv("AUTOPSY_MODEL", "test-model")
    monkeypatch.setenv("AUTOPSY_API_KEY", "not-a-real-key")
    monkeypatch.setenv("AUTOPSY_MAX_STEPS", "4")
    monkeypatch.setenv("AUTOPSY_MAX_TOKENS", "100")
    monkeypatch.setattr(
        "autopsy.transport.LiveBackend",
        lambda settings, timeout=60.0: Scripted(Reply(text="thirty days", usage=5)),
    )
    out = tmp_path / "live" / "groq-test-model-2026-12-05.json"

    code = cli.main(
        [
            "record",
            "--out",
            str(out),
            "--corpus",
            str(CORPUS),
            "--task",
            "What is the refund window?",
            "--session-id",
            "s5",
            "--task-id",
            "t5",
            "--k",
            "2",
        ]
    )

    printed = capsys.readouterr()
    assert code == 0
    assert str(out) in printed.out and "finished" in printed.out
    assert printed.err == ""
    trace = load_trace(out)
    assert trace.document["session"]["model"] == "groq:test-model"
    assert trace.document["session"]["task"]["prompt"] == "What is the refund window?"
    assert trace.document["steps"][0]["step_type"] == "retrieve"


def test_a_missing_live_variable_exits_two_naming_every_offender(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """S4/S24: every missing variable at once, exit 2, and nothing written.

    One variable per attempt is what the single-error form costs a human author, and an unread
    ceiling is not a ceiling, so neither is defaulted.
    """
    names = (
        "AUTOPSY_PROVIDER",
        "AUTOPSY_MODEL",
        "AUTOPSY_API_KEY",
        "AUTOPSY_MAX_STEPS",
        "AUTOPSY_MAX_TOKENS",
    )
    for name in names:
        monkeypatch.delenv(name, raising=False)
    out = tmp_path / "live" / "groq-test-model-2026-12-05.json"

    code = cli.main(
        [
            "record",
            "--out",
            str(out),
            "--corpus",
            str(CORPUS),
            "--task",
            "What is the refund window?",
            "--session-id",
            "s5",
        ]
    )

    printed = capsys.readouterr()
    assert code == 2
    for name in names:
        assert name in printed.err
    assert not out.exists()
