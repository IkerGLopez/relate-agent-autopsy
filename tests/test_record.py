"""The live producer: one run becomes one trace, or nothing is written.

Why these tests exist: `record` is the only command that reads a credential and the only one whose
output a stranger may later read as evidence. Every rule of that path therefore has to be observable
without a network, without a key and without spending a token — a local ``http.server`` stands in for
the provider, and the sanitizer's refusal is asserted on what is *absent* from the disk, because a
refusal that leaves a file behind is not a refusal (S9).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from autopsy.traces import load_trace, load_traces
from tests.support import renamed_session, sample_trace_document, write_trace


def test_a_live_trace_directory_is_invisible_to_the_loader(tmp_path: Path) -> None:
    """S6: a trace under ``traces/live/`` is on disk and never loaded.

    ``load_traces`` is the seam both `build` and `verify` call, and it globs ``*.json`` in exactly
    one directory, so the guarantee is that seam's alone. The pin is honest about its own kind: it
    does not fail against the base tree, so its RED was observed by widening the glob to ``**``,
    which turns it red (L11, S26).
    """
    committed = write_trace(tmp_path, sample_trace_document())
    live = tmp_path / "live"
    live.mkdir()
    write_trace(live, renamed_session(sample_trace_document(), "s2"), name="groq-a-model-b.json")

    loaded = load_traces(tmp_path)

    assert [trace.path for trace in loaded] == [committed]
    assert loaded == (load_trace(committed),)
