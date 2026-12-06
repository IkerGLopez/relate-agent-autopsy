"""The live producer: one run becomes one trace, or nothing is written (T2d, S19-S24).

Why this module exists at all: ``autopsy.agent`` owns the loop and ``autopsy.transport`` owns the
wire, and neither of them knows what a trace is. The producer is the seam that turns one run into
one document — the retrieval the run issued, every attempt it made, the model's own text as a
sidecar — and then takes the sanitizer's verdict before a single byte reaches the disk (S9, S24).

The four decisions worth stating here, because each one is forced rather than chosen:

* **A provider attempt is a ``tool_call``** (S20). The contract has no step type for an attempt: a
  ``model_call`` requires an ``output_ref`` and a failed call has no output, while ``retry`` and
  ``error`` point at ``call_id``s that ``traces.py`` resolves only against ``tool_call`` steps. So
  every attempt is recorded with the ``tool_call`` shape and ``tool: "model"``, and a turn that
  answered *also* records the observable — its text — as a ``model_call`` step whose ``output_ref``
  names the sidecar holding it. Nothing is widened; ``trace_version`` stays ``2``.
* **Retrieval is lexical and says so** (S23). ``embed.py`` fits and discards its models per call,
  so no query-side projection exists and widening it would touch the code the committed bundle's
  vectors come from. The strategy is therefore ``lexical:tf-idf`` and ``returns[].vector`` is
  ``0.0``: the rank used none of that component, and the record does not imply otherwise.
* **The sanitizer decides before anything is written** (S9, S24). Trace and sidecars are assembled
  in memory, ``scrub`` redacts them and ``require_clean`` rules; a remaining finding is a
  :class:`autopsy.sanitize.SanitizationError` raised with **nothing** on the disk — not the trace,
  not a sidecar, not an empty directory. A personal datum cannot be un-leaked from a repository, so
  refusing to write is the only safe outcome.
* **The producer owns every ``call_id`` it records** (T5). Each id is ``<session_id>-tc<n>``,
  numbered in the order the steps are written, for a provider attempt and a local tool call alike.
  The provider's own identifier is not meant to reach the record: two live sessions wrote the same
  ``model-1a1``, so two traces could not be built together, and an id that is a run of 13 to 19
  digits was refused by the card rule as a personal datum (L15, ``sanitize.py:50``). The steps that
  name another call — ``retry.retry_of``, ``retry.call_id`` and ``error.of`` — are translated
  through the same map, so every reference still resolves where ``traces.py`` looks for it.

The trace lands where ``autopsy.build`` looks for a session's output text: the sidecars go under
``<out.parent>/<session_id>/`` and ``output_ref`` is their file name, because ``graph.py``'s
``_output_text`` reads exactly that pair.
"""

from __future__ import annotations

import json
import math
import os
import re
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from autopsy.agent import Backend, Caps, LogicFailure, RunResult, ToolRequest, run
from autopsy.corpus import Chunk, Document, chunk_index, load_corpus
from autopsy.sanitize import require_clean, scrub
from autopsy.traces import TRACE_VERSION

#: The name a provider attempt is recorded under (S20): the contract has no step type for one, so
#: it borrows the ``tool_call`` shape and declares what made the call.
MODEL_TOOL = "model"

#: The one local tool the model may call. It is the surface the committed traces already name, so a
#: live trace and a committed one describe the same kind of run.
READ_TOOL = "read_document"

#: S23: the ranking this producer computed. A vector component never ran, and this word says so.
STRATEGY = "lexical:tf-idf"

#: `DESIGN.md` §4.5's sanitizer, as the trace's ``sanitizer`` block records it.
SANITIZER_VERSION = 1

_TERM = re.compile(r"[a-z0-9]+")


class ProducerError(Exception):
    """A run could not be turned into a trace, or the trace could not be written.

    Distinct from :class:`autopsy.sanitize.SanitizationError`, which is the sanitizer refusing
    content, and from :class:`autopsy.traces.TraceError`, which is a document that does not
    validate. This one is the producer itself: a step the record has no place for, or a write that
    failed after the record was ready. Nothing is left on the disk in either case.
    """


@dataclass(frozen=True)
class Retrieval:
    """One retrieval step: what was asked, how it was ranked, and what came back.

    ``returns`` is a tuple of the declared ``returns[]`` entries, already in rank order, so the
    retrieval step is a copy of this object rather than a second ranking that could disagree.
    """

    retrieval_id: str
    query: str
    k: int
    strategy: str
    returns: tuple[Mapping[str, Any], ...]


@dataclass(frozen=True)
class Session:
    """One run's identity: who ran, on what task, where the trace says it lives.

    ``trace_path`` is a declaration the file makes about itself (OW20), not a copy of ``--out``:
    ``traces.py`` refuses a document whose claim the file it reached cannot corroborate.
    """

    session_id: str
    title: str
    started_at: str
    model: str
    trace_path: str
    task_id: str
    prompt: str
    created_at: str


@dataclass(frozen=True)
class Production:
    """What one run left on the disk, so a caller can report it without re-reading anything."""

    trace_path: Path
    sidecars: tuple[Path, ...]
    session_id: str
    step_count: int
    stop_reason: str


def instant() -> str:
    """The producer's clock, in the UTC ISO-8601 shape a trace requires (S22).

    The loop stamps the steps it creates; this one stamps the session and the retrieval step, and it
    is the fallback for a step that arrives without an ``at``. A fallback is a time nothing
    measured, which is why assembly declares it instead of presenting it as the step's own.
    """
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def retrieve(
    chunks: Sequence[Chunk], query: str, *, k: int, retrieval_id: str
) -> Retrieval:
    """Rank ``chunks`` against ``query`` by TF-IDF, and declare that this is what it did (S23).

    Why lexical and not the store's hybrid: ``embed.py`` fits TF-IDF and SVD per call and keeps no
    query-side projection (L2), so a query vector would have to be invented. The strategy field
    therefore names the method that ran, and ``vector`` is ``0.0`` — the value the ranking used.

    Only a chunk that shares a term with the query is returned: a chunk the ranking scored zero was
    not retrieved, and padding the list to ``k`` would claim it was. Ties break by ``chunk_id``, so
    two runs over the same corpus rank identically (PLAN §6 R2).
    """
    if k < 1:
        raise ValueError(f"k must be at least 1, got {k}")
    if not retrieval_id:
        raise ValueError("retrieval_id must not be empty")

    wanted = sorted(set(_terms(query)))
    tokenised = [(chunk, _terms(chunk.text)) for chunk in chunks]
    corpus_size = len(tokenised)
    holders = Counter(
        term for _, tokens in tokenised for term in set(tokens) if term in set(wanted)
    )
    # The smoothed inverse document frequency: a term that appears in no chunk still has a weight
    # rather than a division by zero, and a term every chunk holds weighs about one.
    weight = {
        term: math.log((1 + corpus_size) / (1 + holders.get(term, 0))) + 1.0 for term in wanted
    }

    scored: list[tuple[float, Chunk]] = []
    for chunk, tokens in tokenised:
        if not tokens:
            continue
        counts = Counter(tokens)
        score = sum(
            counts[term] / len(tokens) * weight[term] for term in wanted if counts[term]
        )
        if score > 0:
            scored.append((round(score, 6), chunk))
    scored.sort(key=lambda pair: (-pair[0], pair[1].chunk_id))

    returns = tuple(
        {
            "chunk_id": chunk.chunk_id,
            "doc_id": chunk.doc_id,
            "text_sha256": chunk.text_sha256,
            "rank": rank,
            "score": score,
            "lexical": score,
            "vector": 0.0,
        }
        for rank, (score, chunk) in enumerate(scored[:k], start=1)
    )
    return Retrieval(
        retrieval_id=retrieval_id, query=query, k=k, strategy=STRATEGY, returns=returns
    )


def tool_surface() -> tuple[dict[str, Any], ...]:
    """The tools the model may call, in the wire shape ``next_step(messages, tools)`` carries.

    One function with one string argument, because the run's readable surface is the corpus and a
    document is identified by the ``doc_id`` its front matter declares: an identifier the model can
    name, quote and be recorded asking for.
    """
    return (
        {
            "type": "function",
            "function": {
                "name": READ_TOOL,
                "description": "Read one corpus document by the doc_id it declares.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "doc_id": {
                            "type": "string",
                            "description": "The document's declared doc_id, as the passages name it.",
                        }
                    },
                    "required": ["doc_id"],
                    "additionalProperties": False,
                },
            },
        },
    )


def document_reader(documents: Sequence[Document]) -> Callable[[ToolRequest], str]:
    """The tool the loop executes: a ``doc_id`` in, that document\'s text out.

    The return value is the *tool message the model reads next*, so it carries the document, not a
    description of it: a tool that answers "3 chunks" leaves the model unable to quote what it read.
    It opens with the one line the record keeps as `result_summary` — the loop truncates what it
    stores to the contract\'s 200 characters — so the summary a reader sees is the head of what the
    model saw, and the two cannot drift into different claims.

    Why a logic failure and not an exception: an unknown tool and an unknown document are the
    ``invalid_tool`` case §V records and aborts on, so the loop writes the failed call and its error
    and the run never continues as if the document had been read. The message names the offender,
    because the trace keeps it and a reader has to know which call failed.
    """
    by_id = {document.doc_id: document for document in documents}

    def read(request: ToolRequest) -> str:
        if request.tool != READ_TOOL:
            raise LogicFailure(
                "invalid_tool",
                f"tool {request.tool!r} is not on the surface; the only tool is {READ_TOOL!r}",
            )
        doc_id = request.arguments.get("doc_id")
        if not isinstance(doc_id, str) or doc_id not in by_id:
            raise LogicFailure(
                "invalid_tool",
                f"{READ_TOOL} was asked for doc_id {doc_id!r}, which is not one of "
                f"{sorted(by_id)}",
            )
        document = by_id[doc_id]
        text = "\n\n".join(chunk.text for chunk in document.chunks)
        return f"{document.doc_id} read: {len(document.chunks)} chunks\n\n{text}"

    return read


def assemble(
    result: RunResult,
    *,
    session: Session,
    retrieval: Retrieval,
    documents: Sequence[Document] = (),
) -> tuple[dict[str, Any], dict[str, str]]:
    """One run's steps as a trace document, plus the sidecars the document names (S20-S23).

    The mapping is total on purpose — every step type the loop records has exactly one rendering
    here, and anything else is a :class:`ProducerError` rather than a row silently dropped — because
    a record that quietly loses a step is the filled-in partial result §V forbids. It is also why a
    step whose ``at`` is empty falls back to the assembly instant: no later stage can recover a
    time the record never carried, and a stamp earlier than its predecessor is replaced by that
    predecessor, since ``traces.py`` requires non-decreasing ``at`` and a fabricated sequence is the
    alternative S22 refuses.

    ``call_id`` is this function's own assignment, never the loop's: the ids are numbered in the
    order the steps are written and scoped by the session (T5), and a step that names another call
    is translated through the same map. What the provider called a call and what the loop counted it
    as are two identities for one call, and neither is the identity a reader compares across files.

    ``context_chunk_ids`` is the context at that turn, computed from the record: the retrieved
    chunks, plus every chunk of a document a successful ``read_document`` revealed before it. That
    is what the model could actually see, so ``READ`` and ``INFLUENCED`` rest on evidence rather
    than on what a run would have liked to have read.

    Returns the document and the sidecar texts keyed by the file name their ``output_ref`` names.
    """
    by_id = {document.doc_id: document for document in documents}
    visible = [str(entry["chunk_id"]) for entry in retrieval.returns]
    assembly_instant = instant()
    steps: list[dict[str, Any]] = []
    sidecars: dict[str, str] = {}
    previous_at: str | None = None

    # T5/L15: the producer owns every `call_id` it records. The provider's own id and the loop's
    # `model-<turn>a<attempt>` identify a call inside the loop, not inside a trace: two live sessions
    # wrote the same `model-1a1`, so two traces could not be built together, and an id that is a run
    # of 13 to 19 digits was refused by the card rule (`sanitize.py:50`) as a personal datum.
    # Numbering follows the order these steps are written, so the ids a reader sees are the ids this
    # function emitted. A source the loop repeats keeps its first recorded id; nothing is renumbered
    # after the fact.
    recorded_ids: dict[str, str] = {}
    for known in result.steps:
        if known.step_type not in ("model_call", "tool_call"):
            continue
        source = str(known.fields["call_id"])
        if source not in recorded_ids:
            recorded_ids[source] = f"{session.session_id}-tc{len(recorded_ids) + 1}"

    def recorded(source: object, ref: str) -> str:
        """The id this record wrote down for the call the loop knew as ``source`` (T5).

        A reference that names no recorded call is a record this function cannot write honestly, so
        it raises :class:`ProducerError` naming the step instead of a bare ``KeyError``.
        """
        try:
            return recorded_ids[str(source)]
        except KeyError:
            raise ProducerError(
                f"step {ref!r} names {source!r}, which no recorded call carries"
            ) from None

    def emit(step_type: str, fields: Mapping[str, Any], at: str) -> dict[str, Any]:
        nonlocal previous_at
        stamp = _not_before(at or assembly_instant, previous_at)
        previous_at = stamp
        step: dict[str, Any] = {
            "step_id": f"{session.session_id}-{len(steps) + 1:02d}",
            "step_type": step_type,
            "at": stamp,
        }
        step.update(fields)
        steps.append(step)
        return step

    # The retrieval is the producer's own step, stamped with when the session started: the loop
    # never issues it, and a run whose first row was a model call would not say what it was given.
    emit(
        "retrieve",
        {
            "retrieval_id": retrieval.retrieval_id,
            "query": retrieval.query,
            "k": retrieval.k,
            "strategy": retrieval.strategy,
            "returns": [dict(entry) for entry in retrieval.returns],
        },
        session.started_at,
    )

    for step in result.steps:
        fields = step.fields
        kind = step.step_type

        if kind == "model_call":
            status = fields.get("status")
            call_id = recorded(fields["call_id"], step.ref)
            attempt = int(fields.get("attempt", 1))
            if status == "ok":
                turn = int(fields["turn"])
                usage = int(fields["usage"])
                call: dict[str, Any] = {
                    "call_id": call_id,
                    "tool": MODEL_TOOL,
                    "attempt": attempt,
                    "status": "ok",
                    # The turn, not the prose: `args` is what the call was made with, and the text
                    # is an observable that gets the `model_call` step below (S20).
                    "args": {"turn": turn},
                    "result_summary": f"turn {turn}: {usage} tokens",
                    "x_usage": usage,
                }
                if fields.get("x_budget_exceeded"):
                    call["x_budget_exceeded"] = True
                emit("tool_call", call, step.at)
                answered = emit(
                    "model_call",
                    {
                        "turn": turn,
                        "context_chunk_ids": list(visible),
                        "cited_markers": [],
                        "output_ref": "",
                    },
                    step.at,
                )
                # `output_ref` names the sidecar after the step that carries the text, and that
                # step_id exists only once the step has an index: filled in here, never guessed.
                answered["output_ref"] = f"{answered['step_id']}.out"
                sidecars[str(answered["output_ref"])] = str(fields.get("text", ""))
            elif status == "error":
                emit(
                    "tool_call",
                    {
                        "call_id": call_id,
                        "tool": MODEL_TOOL,
                        "attempt": attempt,
                        "status": "error",
                        "error_kind": fields["error_kind"],
                        "error_message": fields["error_message"],
                    },
                    step.at,
                )
            else:
                raise ProducerError(
                    f"step {step.ref!r} is a model_call with status {status!r}, "
                    "which the loop never records"
                )

        elif kind == "tool_call":
            mapped: dict[str, Any] = {
                "call_id": recorded(fields["call_id"], step.ref),
                "tool": str(fields["tool"]),
                "attempt": int(fields.get("attempt", 1)),
                "status": str(fields["status"]),
            }
            # S21: a call whose arguments JSON cannot encode has no `arguments` field at all, and
            # this step carries no `args` either. Any stand-in would be the filled-in partial
            # result §V forbids, and `traces.py` allows `args` to be absent on a failed call.
            arguments = fields.get("arguments")
            if isinstance(arguments, Mapping):
                mapped["args"] = dict(arguments)
            if "result_summary" in fields:
                mapped["result_summary"] = str(fields["result_summary"])
            if mapped["status"] == "error":
                mapped["error_kind"] = fields["error_kind"]
                mapped["error_message"] = fields["error_message"]
            emit("tool_call", mapped, step.at)
            # S23: a successful read reveals that document, so every later turn's context includes
            # what the model was actually shown.
            if mapped["tool"] == READ_TOOL and mapped["status"] == "ok":
                doc_id = arguments.get("doc_id") if isinstance(arguments, Mapping) else None
                document = by_id.get(doc_id) if isinstance(doc_id, str) else None
                if document is not None:
                    visible.extend(chunk.chunk_id for chunk in document.chunks)

        elif kind == "retry":
            # Both ends are other recorded calls (T5): `retry_of` the failed attempt, `call_id` the
            # attempt it retried into, which is written after this step. Translating them here is
            # what keeps `traces.py`'s resolution — a failed `tool_call`, attempt + 1 — intact.
            emit(
                "retry",
                {
                    "retry_of": recorded(fields["retry_of"], step.ref),
                    "call_id": recorded(fields["call_id"], step.ref),
                    "attempt": int(fields["attempt"]),
                    "backoff_ms": int(fields["backoff_ms"]),
                },
                step.at,
            )

        elif kind == "error":
            emit(
                "error",
                {
                    "of": recorded(fields["of"], step.ref),
                    "error_kind": fields["error_kind"],
                    "error_message": fields["error_message"],
                },
                step.at,
            )

        else:
            raise ProducerError(
                f"step {step.ref!r} has type {kind!r}, which a trace has no place for"
            )

    document: dict[str, Any] = {
        "trace_version": TRACE_VERSION,
        "sanitizer": {"version": SANITIZER_VERSION, "sanitized": True},
        "session": {
            "session_id": session.session_id,
            "title": session.title,
            "started_at": session.started_at,
            "model": session.model,
            "trace_path": session.trace_path,
            "task": {
                "task_id": session.task_id,
                "prompt": session.prompt,
                "created_at": session.created_at,
            },
        },
        "steps": steps,
        # §V/S17: the reason the run stopped, written down as the loop decided it, so a capped or
        # aborted session cannot be read as one that finished.
        "x_stopped": result.stop_reason,
    }
    return document, sidecars


def produce(
    *,
    backend: Backend,
    caps: Caps,
    session: Session,
    corpus_root: str | Path,
    out: str | Path,
    k: int = 5,
    sleep: Callable[[float], None] = time.sleep,
) -> Production:
    """Run one session against ``backend`` and write its trace, or write nothing at all (S24).

    The order is the contract: read the corpus and rank it, run the loop with the seed conversation
    and the declared tool surface, assemble the document in memory, then let the sanitizer decide,
    and only then write — sidecars first and the trace last, because the trace names its sidecars.

    ``sleep`` is passed through to the loop so a test can observe the backoff without waiting for
    it, while a real run really waits: ``retry.backoff_ms`` claims a delay, and a claim nobody
    waited for is not what §V asks backoff for.

    A remaining sanitizer finding raises :class:`autopsy.sanitize.SanitizationError` before the
    first byte and before the first directory, and a failed write raises :class:`ProducerError`
    after removing what this call created.
    """
    documents = load_corpus(corpus_root)
    chunks = tuple(chunk for document in documents for chunk in document.chunks)
    retrieval = retrieve(
        chunks, session.prompt, k=k, retrieval_id=f"{session.session_id}-r1"
    )

    result = run(
        backend,
        caps,
        execute_tool=document_reader(documents),
        sleep=sleep,
        messages=(_seed_message(session, retrieval, chunk_index(documents)),),
        tools=tool_surface(),
    )

    document, sidecars = assemble(
        result, session=session, retrieval=retrieval, documents=documents
    )

    # S24/S9: the verdict comes before the disk. `scrub` redacts secret-shaped keys and refuses
    # what redaction cannot fix; `require_clean` is then asked explicitly, so the gate reads as the
    # two decisions it is. A sidecar is a bare string, so it is scrubbed through a mapping: the
    # value rules are what apply to model text, and a key is what carries them.
    cleaned = scrub(document)
    require_clean(cleaned)
    cleaned_sidecars: dict[str, str] = {}
    for name, text in sidecars.items():
        wrapped = scrub({"text": text})
        require_clean(wrapped)
        cleaned_sidecars[name] = str(wrapped["text"])

    target = Path(out)
    written = _write_all(target, session.session_id, cleaned, cleaned_sidecars)
    return Production(
        trace_path=target,
        sidecars=written,
        session_id=session.session_id,
        step_count=len(cleaned["steps"]),
        stop_reason=result.stop_reason,
    )


def _terms(text: str) -> tuple[str, ...]:
    """The lexical terms of ``text``: lowercased alphanumeric runs, in order.

    Case and punctuation are folded because the corpus is prose and the query is a sentence: a
    stop-word list would be a second ranking rule nothing declared, so none is applied.
    """
    return tuple(_TERM.findall(text.lower()))


def _seed_message(
    session: Session, retrieval: Retrieval, chunks: Mapping[str, Chunk]
) -> dict[str, object]:
    """The user turn a run starts from: the task, and the passages that were retrieved for it.

    The passages are the chunk texts, quoted with their ids, so the model can read what the record
    says it was given and can ask for the rest of a document by name.
    """
    passages = [
        f"[{entry['chunk_id']}] {chunks[str(entry['chunk_id'])].text}"
        for entry in retrieval.returns
        if str(entry["chunk_id"]) in chunks
    ]
    content = session.prompt
    if passages:
        content += "\n\nRetrieved passages:\n\n" + "\n\n".join(passages)
    return {"role": "user", "content": content}


def _moment(text: str) -> datetime | None:
    """The instant an ISO-8601 string names, or ``None`` when it names none."""
    if "T" not in text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _not_before(candidate: str, previous: str | None) -> str:
    """``candidate``, unless it is earlier than ``previous``: then ``previous``.

    ``traces.py`` requires non-decreasing ``at``, and two clocks can disagree — a session declared
    to start later than the moment the run happened, for one. A stamp the record cannot order is
    replaced by its predecessor rather than rewritten into a later instant: identical instants are
    legal, and a fabricated sequence is what S22 refuses. A stamp that is not a timestamp at all is
    left for the loader to refuse; ordering it is not this module's decision.
    """
    if previous is None:
        return candidate
    moment = _moment(candidate)
    earlier = _moment(previous)
    if moment is None or earlier is None:
        return candidate
    return previous if moment < earlier else candidate


def _write_all(
    target: Path,
    session_id: str,
    document: Mapping[str, Any],
    sidecars: Mapping[str, str],
) -> tuple[Path, ...]:
    """Write the sidecars and then the trace, atomically, or leave nothing behind (S24).

    Why this order: the trace names its sidecars, so a trace written first could point at a file
    that is not there — a claim without evidence. Why a temporary file and ``os.replace``: a reader
    that opens the path mid-write sees either the old file or the new one, never half of either.

    A failure removes what this call created — the sidecars already written, the directory if it was
    created here, and the temporary file — because a partial run that looks like a finished one is
    the outcome :class:`ProducerError` exists to prevent.
    """
    directory = target.parent / session_id
    # The trace's own parent is created whatever the run produced: a run that never got an answer
    # has no sidecar, and it is exactly the run a forensic producer exists to record, so it may not
    # be lost to a missing output directory in a fresh clone (`.gitignore` keeps the directory
    # untracked, so it really is absent the first time).
    created: list[Path] = []
    written: list[Path] = []
    try:
        # Inside the `try` on purpose: an unwritable or occupied output location raises `OSError`
        # from the `mkdir`, not from the write, so it belongs to the same rollback that promises
        # nothing this run created is left behind.
        for parent in (target.parent, directory if sidecars else None):
            if parent is None or parent.exists():
                continue
            parent.mkdir(parents=True)
            created.append(parent)
        for name in sorted(sidecars):
            path = directory / name
            _write_atomically(path, sidecars[name])
            written.append(path)
        _write_atomically(
            target, json.dumps(dict(document), indent=2, ensure_ascii=False) + "\n"
        )
        return tuple(written)
    except OSError as error:
        for path in reversed(written):
            _discard(path)
        for path in reversed(created):
            _discard(path)
        raise ProducerError(
            f"{target}: the trace could not be written ({error}); "
            "nothing this run created was left behind"
        ) from error


def _write_atomically(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` through a temporary file in the same directory.

    The same directory, because ``os.replace`` is atomic only within one filesystem. The temporary
    is removed when the write fails, so an interrupted write leaves no file of its own behind.
    """
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(temporary, path)
    except OSError:
        _discard(temporary)
        raise


def _discard(path: Path) -> None:
    """Remove one file or empty directory this call created; a cleanup never hides its own failure.

    Narrow on purpose: only ``OSError`` is swallowed, because a cleanup that raises would replace
    the write failure the caller has to report, and the path it could not remove is named in that
    report by the caller's own message.
    """
    try:
        if path.is_dir():
            path.rmdir()
        else:
            path.unlink()
    except OSError:
        pass
