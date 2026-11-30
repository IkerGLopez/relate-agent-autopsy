"""`python -m autopsy verify`: the committed bundle against a rebuild of the committed sources.

`PLAN.md` §3 M4's DoD 2 asks for exactly this and for the suite to carry it; `CONSTITUTION.md` §4(d)
names it as the fourth block the tests must contain. Until this file existed nothing compared a
build with `store/autopsy.rl`: `tests/test_invariants.py` compares two *fresh* builds with each
other, which is a different claim (determinism, not freshness).

Comparison is normalized and nothing else is compared. Two runs of one statement on one store can
disagree in row order and in the order of a `collect(DISTINCT …)` cell without disagreeing about
the answer (`DESIGN.md` §3 Q2, §6.5), so both are removed; `timings` and `planCache` never reach a
caller at all, because `store.query` returns only the `data` list. The bundle's bytes are never
compared: `DESIGN.md` §2 rules it out, and a rebuilt store is a different file that means the same
thing.

Every test here skips when the binary is absent (`AGENTS.md` "Tests": the suite passes on a machine
with no `relate` and no network).
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

import pytest

from autopsy import __main__ as cli
from autopsy import report, verify
from autopsy.store import RelateNotFound, locate_binary

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_STORE = ROOT / "store" / "autopsy.rl"
TRACES_DIR = ROOT / "traces"
CORPUS_DIR = ROOT / "corpus"
POLICIES_PATH = ROOT / "policies" / "policies.json"


def _require_binary() -> None:
    """Skip when the CLI is absent: the suite has to pass without it."""
    try:
        locate_binary()
    except RelateNotFound as missing:
        pytest.skip(str(missing))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_committed_bundle_is_what_the_committed_sources_regenerate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The regeneration block of `CONSTITUTION.md` §4(d). This is the claim `PLAN.md` M7.2 repeats
    # before submission, so it is asserted against the artefact a judge opens, not a copy of it, and
    # through the same repository-relative sources `python -m autopsy verify` uses: a
    # `Document.path` keeps the spelling it was loaded with (recorded as open work, not fixed here).
    _require_binary()
    monkeypatch.chdir(ROOT)
    before = _sha256(COMMITTED_STORE)

    result = verify.verify_bundle()

    assert result.equal, "\n".join(result.differences)
    assert result.differences == ()
    assert result.committed_counts == result.rebuilt_counts
    assert _sha256(COMMITTED_STORE) == before, "verify rewrote the bundle it was reading"


def test_verify_reports_equality_on_stdout_and_exits_zero(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _require_binary()
    monkeypatch.chdir(ROOT)

    code = cli.main(["verify"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out.startswith("store/autopsy.rl: equal — ")
    assert "4 statements" in captured.out
    assert "session provenance" in captured.out
    assert "27 nodes" in captured.out
    assert "34 relationships" in captured.out


def test_a_bundle_built_from_other_sources_differs_and_says_so(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # One session instead of three: the bundle on disk is real and readable, and it is not what
    # these sources regenerate. A check that only opened the store would call this a pass.
    _require_binary()
    monkeypatch.chdir(ROOT)
    partial = tmp_path / "traces"
    partial.mkdir()
    shutil.copy2(TRACES_DIR / "s1.json", partial / "s1.json")

    result = verify.verify_bundle(
        store=COMMITTED_STORE,
        traces=partial,
        corpus=Path("corpus"),
        policies=Path("policies") / "policies.json",
    )

    assert not result.equal
    assert result.committed_counts != result.rebuilt_counts
    assert any("nodes" in difference for difference in result.differences), result.differences


def test_a_difference_is_reported_on_stderr_with_a_non_zero_exit(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The mapping, not the comparison: a differing result must never leave through stdout with
    # exit 0, where a script would read it as a pass (constitution §VII).
    differing = verify.Verification(
        store=Path("store/autopsy.rl"),
        equal=False,
        committed_counts={"nodes": 27, "relationships": 34},
        rebuilt_counts={"nodes": 26, "relationships": 34},
        differences=("nodes: committed 27, rebuilt 26",),
        statements=0,
    )
    monkeypatch.setattr(cli, "verify_bundle", lambda **_: differing)

    code = cli.main(["verify"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "store/autopsy.rl: differs — " in captured.err
    assert "nodes: committed 27, rebuilt 26" in captured.err


def test_a_missing_bundle_is_reported_instead_of_rebuilt_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `verify` reports; it does not heal. A missing deliverable is missing, and writing a fresh one
    # would hide that from whoever runs the command to check.
    _require_binary()
    monkeypatch.chdir(ROOT)
    absent = tmp_path / "autopsy.rl"

    with pytest.raises(report.MissingStore) as raised:
        verify.verify_bundle(
            store=absent,
            traces=Path("traces"),
            corpus=Path("corpus"),
            policies=Path("policies") / "policies.json",
        )

    assert str(absent) in str(raised.value)
    assert not absent.exists()


def test_a_differently_spelled_corpus_root_is_named_in_the_difference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # OW20, pinned so the limitation cannot change silently. `Document.path` records the corpus
    # argument's own spelling, so this rebuild is the same graph with a different `document_path`.
    # "the answers differ (1 row(s) committed, 1 rebuilt)" tells a reader nothing they can act on;
    # naming the field is the difference between a diagnostic and a shrug.
    _require_binary()
    monkeypatch.chdir(ROOT)

    result = verify.verify_bundle(
        store=COMMITTED_STORE,
        traces=Path("traces"),
        corpus=CORPUS_DIR,
        policies=Path("policies") / "policies.json",
    )

    assert not result.equal
    assert result.committed_counts == result.rebuilt_counts, (
        "the graph size is not what differs here, only the recorded path",
    )
    assert [difference for difference in result.differences if "document_path" in difference], (
        result.differences
    )
    assert not [
        difference
        for difference in result.differences
        if difference.startswith(("q1b_chain", "q3_uncovered"))
    ], "only the statements that project document_path can differ: the diagnosis must be precise"


def test_verify_sees_a_trace_path_recorded_from_a_differently_spelled_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # `Session.trace_path` keeps the traces argument's spelling for the same reason `Document.path`
    # keeps the corpus one, and **no statement in `queries/` projects it** — so before this test,
    # a bundle carrying absolute trace paths passed `verify` as equal. A check that cannot see a
    # field the build writes is not checking the store; it is checking four statements about it.
    _require_binary()
    monkeypatch.chdir(ROOT)

    result = verify.verify_bundle(
        store=COMMITTED_STORE,
        traces=TRACES_DIR,
        corpus=Path("corpus"),
        policies=Path("policies") / "policies.json",
    )

    assert not result.equal
    assert result.committed_counts == result.rebuilt_counts
    assert [difference for difference in result.differences if "trace_path" in difference], (
        result.differences
    )


def test_normalization_removes_order_and_nothing_else() -> None:
    # §6.5: row order and the order inside a `collect(DISTINCT …)` cell are not part of an answer.
    left: list[dict[str, Any]] = [
        {"session_id": "s1", "sessions": ["s2", "s1"], "count": 2},
        {"session_id": "s2", "sessions": ["s2", "s1"], "count": 2},
    ]
    right: list[dict[str, Any]] = [
        {"count": 2, "sessions": ["s1", "s2"], "session_id": "s2"},
        {"count": 2, "sessions": ["s1", "s2"], "session_id": "s1"},
    ]

    assert verify.normalize_rows(left) == verify.normalize_rows(right)


def test_normalization_keeps_every_real_difference() -> None:
    # The other half of the rule: normalization that swallowed a changed value would turn the
    # regeneration block into a check that always passes.
    left = [{"decision_id": "d1", "amount": 4800, "sessions": ["s1", "s2"]}]
    right = [{"decision_id": "d1", "amount": 4800, "sessions": ["s1"]}]
    missing_row = left + [{"decision_id": "d2", "amount": 4200, "sessions": ["s2"]}]

    assert verify.normalize_rows(left) != verify.normalize_rows(right)
    assert verify.normalize_rows(left) != verify.normalize_rows(missing_row)
