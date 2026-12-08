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
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from autopsy import __main__ as cli
from autopsy import report, verify
from autopsy.build import build_store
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
    assert "80 nodes" in captured.out
    assert "128 relationships" in captured.out


def test_a_bundle_built_from_other_sources_differs_and_says_so(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # One session instead of eleven: the bundle on disk is real and readable, and it is not what
    # these sources regenerate. A check that only opened the store would call this a pass.
    _require_binary()
    monkeypatch.chdir(ROOT)
    partial = tmp_path / "traces"
    partial.mkdir()
    shutil.copy2(TRACES_DIR / "s1.json", partial / "s1.json")
    # `s1` read `doc-poison#0` and nothing else, so only the rule stated in that chunk can be built
    # from this reduced source set: the other three bind chunks no session in it ever read, and the
    # builder refuses a policy no session makes reachable.
    declared = json.loads(POLICIES_PATH.read_text(encoding="utf-8"))
    partial_policies = tmp_path / "policies.json"
    partial_policies.write_text(
        json.dumps(
            {
                "policies": [
                    entry
                    for entry in declared["policies"]
                    if entry["chunk_id"] == "doc-poison#0"
                ]
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    result = verify.verify_bundle(
        store=COMMITTED_STORE,
        traces=partial,
        corpus=Path("corpus"),
        policies=partial_policies,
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


def test_a_differently_spelled_corpus_root_is_the_same_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # OW20, closed: `Document.path` is the path the document declares in its front matter, not the
    # corpus argument's spelling, so an absolute root and a relative one are the same store. Before
    # this, the same graph answered with a different `document_path` and `verify` called it a
    # difference a reader could not act on.
    _require_binary()
    monkeypatch.chdir(ROOT)

    result = verify.verify_bundle(
        store=COMMITTED_STORE,
        traces=Path("traces"),
        corpus=CORPUS_DIR,
        policies=Path("policies") / "policies.json",
    )

    assert result.equal, result.differences
    assert result.committed_counts == result.rebuilt_counts


def test_a_differently_spelled_traces_root_is_the_same_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # `Session.trace_path` is the declaration in the trace, so the absolute root names `traces/s1.json`
    # too. No statement in `queries/` projects that field, which is why `verify` compares it through
    # its own statement: without that, this rebuild passed as equal while naming another path.
    _require_binary()
    monkeypatch.chdir(ROOT)

    result = verify.verify_bundle(
        store=COMMITTED_STORE,
        traces=TRACES_DIR,
        corpus=Path("corpus"),
        policies=Path("policies") / "policies.json",
    )

    assert result.equal, result.differences
    assert result.committed_counts == result.rebuilt_counts


def test_a_session_recorded_under_another_path_is_a_difference(tmp_path: Path) -> None:
    # R3-001 of the first OW20 review: `Session.trace_path` is the one recorded property no
    # demonstration statement projects, so `verify` carries its own statement for it. Without this
    # test nothing fails when that statement is dropped — the equality test alone would still pass,
    # because both sides would simply stop being asked.
    _require_binary()
    elsewhere = tmp_path / "other"
    elsewhere.mkdir()
    for index in range(1, 12):
        text = (TRACES_DIR / f"s{index}.json").read_text(encoding="utf-8")
        (elsewhere / f"s{index}.json").write_text(
            text.replace(f'"traces/s{index}.json"', f'"other/s{index}.json"'), encoding="utf-8"
        )
    bundle = tmp_path / "a.rl"
    build_store(TRACES_DIR, CORPUS_DIR, POLICIES_PATH, bundle)

    result = verify.verify_bundle(
        store=bundle,
        traces=elsewhere,
        corpus=CORPUS_DIR,
        policies=POLICIES_PATH,
    )

    assert not result.equal
    assert result.committed_counts == result.rebuilt_counts, (
        "only the recorded provenance differs here, not the graph"
    )
    assert [difference for difference in result.differences if "trace_path" in difference], (
        result.differences
    )


def test_normalization_removes_order_only_where_a_set_was_declared() -> None:
    # §6.5: row order and the order inside a `collect(DISTINCT …)` cell are not part of an answer.
    left: list[dict[str, Any]] = [
        {"session_id": "s1", "sessions": ["s2", "s1"], "count": 2},
        {"session_id": "s2", "sessions": ["s2", "s1"], "count": 2},
    ]
    right: list[dict[str, Any]] = [
        {"count": 2, "sessions": ["s1", "s2"], "session_id": "s2"},
        {"count": 2, "sessions": ["s1", "s2"], "session_id": "s1"},
    ]

    assert verify.normalize_rows(left, ("sessions",)) == verify.normalize_rows(
        right, ("sessions",)
    )


def test_normalization_keeps_the_order_of_a_path() -> None:
    # R3-001, and the reason `unordered` is a declaration rather than "every list": Q1B's `chain`
    # and `edges` *are* the causal path, so two stores that reorder it answer differently. Sorting
    # every list made `verify` report that as equal.
    left = [{"session_id": "s1", "chain": ["Session", "Chunk", "Decision"]}]
    right = [{"session_id": "s1", "chain": ["Chunk", "Session", "Decision"]}]

    assert verify.normalize_rows(left) != verify.normalize_rows(right)


def test_only_the_columns_that_are_sets_are_declared_unordered() -> None:
    # The declaration lives with the columns, so the renderer and the check cannot disagree about
    # which cells are sets. Q1B declares none: its lists are ordered by definition.
    declared = {block.name: block.unordered for section in report.SECTIONS for block in section.blocks}

    assert declared == {
        "q1a_evidence": ("read_in_sessions",),
        "q1b_chain": (),
        "q2_fanout": ("sessions",),
        "q3_uncovered": ("policy_ids",),
    }


def test_the_pinned_binary_reaches_every_store_access(monkeypatch: pytest.MonkeyPatch) -> None:
    # R4-BINARY-IGNORED: `verify_bundle(binary=…)` used it for `relate info`, the rebuild and the
    # counts, then compared the four statements through the default binary — so a caller pinning an
    # engine could get a verdict computed by a different one. The seam is replaced here so the
    # forwarding is what the test observes, with no engine involved.
    seen: list[object] = []

    def record_run(name: str, store: object, params: object = None, **kwargs: object):
        seen.append(kwargs.get("binary"))
        return []

    def record_statement(store: object, statement: str, **kwargs: object):
        seen.append(kwargs.get("binary"))
        return []

    monkeypatch.setattr(verify.queries, "run", record_run)
    monkeypatch.setattr(verify, "run_statement", record_statement)
    monkeypatch.setattr(verify, "build_store", lambda *a, **k: None)
    monkeypatch.setattr(verify, "counts", lambda *a, **k: {"nodes": 0, "relationships": 0})
    monkeypatch.setattr(
        verify.report, "provenance", lambda *a, **k: {"nodes": 0, "relationships": 0}
    )

    result = verify.verify_bundle(binary="pinned-relate")

    assert result.equal
    assert seen and all(binary == "pinned-relate" for binary in seen), seen
    assert len(seen) == 2 + 2 * sum(len(section.blocks) for section in report.SECTIONS)


def test_normalization_keeps_every_real_difference() -> None:
    # The other half of the rule: normalization that swallowed a changed value would turn the
    # regeneration block into a check that always passes.
    left = [{"decision_id": "d1", "amount": 4800, "sessions": ["s1", "s2"]}]
    right = [{"decision_id": "d1", "amount": 4800, "sessions": ["s1"]}]
    missing_row = left + [{"decision_id": "d2", "amount": 4200, "sessions": ["s2"]}]

    assert verify.normalize_rows(left) != verify.normalize_rows(right)
    assert verify.normalize_rows(left) != verify.normalize_rows(missing_row)
