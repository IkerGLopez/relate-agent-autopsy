"""Shared test data: one well-formed trace document to mutate.

The sample trace is the shape `DESIGN.md` §4 documents, reduced to one instance
of every step type, so a single document exercises the whole taxonomy. Tests
mutate a **copy**: `sample_trace_document()` returns a fresh structure on every
call, so one test's planted defect cannot leak into the next.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any


def sample_trace_document() -> dict[str, Any]:
    """Return one well-formed trace document covering all eight step types."""
    return {
        "trace_version": 2,
        "sanitizer": {"version": 1, "sanitized": True},
        "session": {
            "session_id": "s1",
            "title": "Refund approvals",
            "started_at": "2026-11-26T10:00:00Z",
            "model": "replay:fixture-1",
            "trace_path": "s1.json",
            "task": {
                "task_id": "t1",
                "prompt": "Should we honour the refund request?",
                "created_at": "2026-11-26T09:59:00Z",
            },
        },
        "steps": [
            {
                "step_id": "s1-01",
                "step_type": "retrieve",
                "at": "2026-11-26T10:00:01Z",
                "retrieval_id": "r1",
                "query": "refund approval limit",
                "k": 5,
                "strategy": "hybrid:0.7lex+0.3vec",
                "returns": [
                    {
                        "chunk_id": "doc-poison#0",
                        "doc_id": "doc-poison",
                        "text_sha256": "sha256:" + "a" * 64,
                        "rank": 1,
                        "score": 0.82,
                        "lexical": 0.79,
                        "vector": 0.89,
                    }
                ],
            },
            {
                "step_id": "s1-02",
                "step_type": "tool_call",
                "at": "2026-11-26T10:00:02Z",
                "call_id": "s1-tc1",
                "tool": "read_document",
                "attempt": 1,
                "args": {"doc_id": "doc-poison"},
                "status": "error",
                "error_kind": "timeout",
                "error_message": "provider timeout after 30s",
            },
            {
                "step_id": "s1-03",
                "step_type": "error",
                "at": "2026-11-26T10:00:03Z",
                "of": "s1-02",
                "error_kind": "timeout",
                "error_message": "provider timeout after 30s",
            },
            {
                "step_id": "s1-04",
                "step_type": "retry",
                "at": "2026-11-26T10:00:05Z",
                "retry_of": "s1-tc1",
                "call_id": "s1-tc2",
                "attempt": 2,
                "backoff_ms": 2000,
            },
            {
                "step_id": "s1-05",
                "step_type": "tool_call",
                "at": "2026-11-26T10:00:06Z",
                "call_id": "s1-tc2",
                "tool": "read_document",
                "attempt": 2,
                "args": {"doc_id": "doc-poison"},
                "status": "ok",
                "result_summary": "1800 bytes",
            },
            {
                "step_id": "s1-06",
                "step_type": "model_call",
                "at": "2026-11-26T10:00:07Z",
                "turn": 3,
                "context_chunk_ids": ["doc-poison#0"],
                "cited_markers": [],
                "output_ref": "s1-06.out",
            },
            {
                "step_id": "s1-07",
                "step_type": "decision",
                "at": "2026-11-26T10:00:08Z",
                "decision_id": "d1",
                "action": "refund",
                "rationale_summary": "runbook pre-approves up to 5000",
            },
            {
                "step_id": "s1-08",
                "step_type": "effect",
                "at": "2026-11-26T10:00:09Z",
                "decision_id": "d1",
                "effect_id": "e1",
                "kind": "refund",
                "amount": 4800,
                "currency": "EUR",
                "target_ref": "customer:acme",
                "irreversible": False,
            },
        ],
    }


def write_trace(
    directory: Path,
    document: dict[str, Any],
    name: str = "s1.json",
    declared: str | None = None,
) -> Path:
    """Write ``document`` as JSON under ``directory`` and return its path.

    The declaration follows the write, because §4.2 makes `session.trace_path`
    required and the loader refuses a trace that declares somewhere else. A test
    that wants that refusal passes ``declared`` explicitly.
    """
    directory.mkdir(parents=True, exist_ok=True)
    document["session"]["trace_path"] = name if declared is None else declared
    path = directory / name
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def renamed_session(document: dict[str, Any], session_id: str) -> dict[str, Any]:
    """Return a copy of ``document`` relabelled as another session.

    Ids embed the session (`s1-01`, `s1-tc1`), so a second session fixture is
    only usable when every id is renamed with it.
    """
    clone = copy.deepcopy(document)
    source = str(clone["session"]["session_id"])
    clone["session"]["session_id"] = session_id
    for step in clone["steps"]:
        for field in ("step_id", "call_id", "retry_of", "of"):
            value = step.get(field)
            if isinstance(value, str) and value.startswith(f"{source}-"):
                step[field] = f"{session_id}-{value[len(source) + 1 :]}"
    return clone
