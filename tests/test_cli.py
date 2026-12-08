"""The command surface: three working commands.

The CLI is what a judge types, so its two promises are pinned here: `build`
writes the store and prints the counts a reader can check against `relate info`,
and it fails with code 1 and a nameable reason instead of writing half a store.
The behaviour of `demo` and `verify` is pinned where their rules live
(`tests/test_report.py`, `tests/test_verify.py`); this module only checks that
the surface is complete and announces itself honestly.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from autopsy.__main__ import main
from autopsy.store import RelateNotFound, locate_binary
from tests.support import sample_trace_document, write_trace

ROOT = Path(__file__).resolve().parents[1]
POLICIES = ROOT / "policies" / "policies.json"


def _relate_available() -> bool:
    try:
        locate_binary()
    except RelateNotFound:
        return False
    return True


needs_relate = pytest.mark.skipif(
    not _relate_available(), reason="the relate binary is not available here"
)


def test_help_names_every_command(capsys: pytest.CaptureFixture[str]) -> None:
    # Three commands, all implemented as of M4; M5 quotes these names in the README.
    with pytest.raises(SystemExit) as raised:
        main(["--help"])

    assert raised.value.code == 0
    printed = capsys.readouterr().out
    for command in ("build", "demo", "verify"):
        assert command in printed
    assert "not implemented" not in printed


def test_help_names_every_build_option(capsys: pytest.CaptureFixture[str]) -> None:
    # A flag nobody can discover is a flag nobody uses, and M5 quotes these.
    with pytest.raises(SystemExit) as raised:
        main(["build", "--help"])

    assert raised.value.code == 0
    printed = capsys.readouterr().out
    for option in ("--traces", "--corpus", "--policies", "--out"):
        assert option in printed


def test_a_missing_trace_directory_is_a_failure_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "autopsy.rl"

    code = main(["build", "--traces", str(tmp_path / "absent"), "--out", str(out)])

    assert code == 1
    assert not out.exists()
    printed = capsys.readouterr().err
    assert "absent" in printed
    assert "Nothing was written" in printed


def test_a_refused_trace_declaration_leaves_an_existing_bundle_untouched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # OW20, and the invariant `AGENTS.md` "Tests" asks for: the loader refuses before the first
    # statement runs, so a rejected source cannot touch a bundle that is already there. Half a store
    # that looks rebuilt is the failure this pins.
    bundle = tmp_path / "autopsy.rl"
    original = b"the bundle already on disk, byte for byte\n"
    bundle.write_bytes(original)
    traces = tmp_path / "traces"
    traces.mkdir()
    write_trace(traces, sample_trace_document(), declared="")

    code = main(
        [
            "build",
            "--traces",
            str(traces),
            "--corpus",
            str(ROOT / "corpus"),
            "--policies",
            str(POLICIES),
            "--out",
            str(bundle),
        ]
    )

    assert code == 1
    printed = capsys.readouterr().err
    assert "session.trace_path: must not be empty" in printed
    assert "Nothing was written" in printed
    assert bundle.read_bytes() == original


def test_a_refused_corpus_declaration_leaves_an_existing_bundle_untouched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = tmp_path / "autopsy.rl"
    original = b"the bundle already on disk, byte for byte\n"
    bundle.write_bytes(original)
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "refunds.md").write_text(
        "---\ndoc_id: doc-poison\ntitle: Refunds\n---\nbody\n", encoding="utf-8"
    )

    code = main(
        [
            "build",
            "--traces",
            str(ROOT / "traces"),
            "--corpus",
            str(corpus),
            "--policies",
            str(POLICIES),
            "--out",
            str(bundle),
        ]
    )

    assert code == 1
    printed = capsys.readouterr().err
    assert "front matter is missing 'path'" in printed
    assert bundle.read_bytes() == original


@needs_relate
def test_build_writes_the_bundle_and_reports_its_counts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "autopsy.rl"

    code = main(
        [
            "build",
            "--traces",
            str(ROOT / "traces"),
            "--corpus",
            str(ROOT / "corpus"),
            "--policies",
            str(POLICIES),
            "--out",
            str(out),
        ]
    )

    assert code == 0, capsys.readouterr().err
    assert out.exists()
    printed = capsys.readouterr().out
    assert "76 nodes" in printed
    assert "123 edges" in printed
