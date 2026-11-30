"""The command surface: two working commands, one honest stub.

The CLI is what a judge types, so its two promises are pinned here: `build`
writes the store and prints the counts a reader can check against `relate info`,
and it fails with code 1 and a nameable reason instead of writing half a store.
`demo` reports on the committed store and its own behaviour is pinned in
`tests/test_report.py`. `verify` keeps exiting 3 until its milestone, because a
stub that returns 0 would be indistinguishable from success (constitution §VII).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from autopsy.__main__ import EXIT_NOT_IMPLEMENTED, main
from autopsy.store import RelateNotFound, locate_binary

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


def test_verify_still_declares_itself_unimplemented(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # `demo` moved out of this test at M4; returning 0 for `verify` before it compares anything
    # would be indistinguishable from a green check (constitution §VII).
    assert main(["verify"]) == EXIT_NOT_IMPLEMENTED
    assert "not implemented yet" in capsys.readouterr().err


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
    assert "27 nodes" in printed
    assert "34 edges" in printed
