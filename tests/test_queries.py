"""The three demonstration queries, answered from the committed store.

`PLAN.md` §3 M3 states the four claims this module pins: the causal path with its
evidence (S1), the cross-session fan-out a span tree cannot show (S2), the exact
set of decisions with no valid policy and no false positive (S3), and that all
three run with no network and no credentials (S4). `DESIGN.md` §3 is the
authority for the statements; they are executed from `queries/`, never from a
copy, so a test cannot agree with a stale text.

Three choices that are not stylistic:

- **The target is `store/autopsy.rl`, the committed bundle** — not a fresh build.
  §I's claim is that a stranger can open the artefact, and a query answered from a
  build of the moment would not test that claim at all.
- **List members are compared as sets.** `collect(DISTINCT ...)` returns whatever
  order the engine produced (observed: `["s2","s1"]`), so the contract is the set
  of sessions, never its order; rendering order belongs to the report (§3 Q2).
- **The three coverage verdicts get their own stores where the committed one cannot isolate them.**
  The committed eleven sessions now produce all four verdict classes (T2 of
  `odd/tasks/data-mass.md`), but they cannot show one rule reaching a decision and another missing
  it, so three temporary stores are built from the committed traces: one rule per fixture, plus a
  three-rule store that must answer nothing for a decision one covering rule already authorizes
  (R3-001). One build per claim, and a red here can never explain a green above.

Every test that drives the CLI skips when the binary is absent (`AGENTS.md`
"Tests": the suite passes on a machine with no `relate` and no network).
"""

from __future__ import annotations

import json
import os
import socket
from pathlib import Path
from typing import Any

import pytest

from autopsy import queries
from autopsy.build import build_store
from autopsy.store import QueryParameterError, RelateNotFound, locate_binary, query

ROOT = Path(__file__).resolve().parents[1]
TRACES_DIR = ROOT / "traces"
CORPUS_DIR = ROOT / "corpus"
POLICIES_PATH = ROOT / "policies" / "policies.json"
COMMITTED_STORE = ROOT / "store" / "autopsy.rl"


def _require_binary() -> None:
    """Skip when the CLI is absent: the suite has to pass without it."""
    try:
        locate_binary()
    except RelateNotFound as missing:
        pytest.skip(str(missing))


@pytest.fixture(scope="module")
def store() -> Path:
    """The committed bundle: what a judge opens, and what §I claims is enough."""
    _require_binary()
    if not COMMITTED_STORE.is_file():
        pytest.fail(f"{COMMITTED_STORE} is missing; run `python -m autopsy build` first")
    return COMMITTED_STORE


def _rules(directory: Path, *overrides: dict[str, Any]) -> Path:
    """The committed rule, plus each override, as a temporary policies file."""
    committed = json.loads(POLICIES_PATH.read_text(encoding="utf-8"))["policies"][0]
    entries = [dict(committed, **override) for override in overrides]
    path = directory / "policies.json"
    path.write_text(json.dumps({"policies": entries}, indent=2) + "\n", encoding="utf-8")
    return path


def _built_store(
    tmp_path_factory: pytest.TempPathFactory,
    prefix: str,
    *overrides: dict[str, Any],
) -> Path:
    """One build of the committed traces under the rules a test names."""
    _require_binary()
    directory = tmp_path_factory.mktemp(prefix)
    bundle = directory / "autopsy.rl"
    build_store(TRACES_DIR, CORPUS_DIR, _rules(directory, *overrides), bundle)
    return bundle


_STRICTER = {
    "policy_id": "policy-stricter-ceiling",
    "title": "Stricter refund ceiling",
    "max_amount": 100,
}
_OTHER_CURRENCY = {
    "policy_id": "policy-other-currency",
    "title": "Refund ceiling in another currency",
    "currency": "USD",
}
#: A retired credit rule whose own ceiling the committed credit sits comfortably inside, so nothing
#: about the amount is wrong and `status` is the only ground left for a verdict.
_RETIRED_CREDIT = {
    "policy_id": "policy-credit-legacy",
    "title": "Credit cap, retired",
    "effect_kind": "credit",
    "max_amount": 500,
    "currency": "EUR",
    "status": "retired",
}


@pytest.fixture(scope="module")
def three_rule_store(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One decision, three rules: covering, breached and in another currency."""
    return _built_store(tmp_path_factory, "autopsy-three-rules", {}, _STRICTER, _OTHER_CURRENCY)


@pytest.fixture(scope="module")
def other_currency_store(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Only a rule in another currency: no valid policy, and no breach either."""
    return _built_store(tmp_path_factory, "autopsy-other-currency", _OTHER_CURRENCY)


@pytest.fixture(scope="module")
def stricter_ceiling_store(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Only a ceiling below both refunds: the rule reaches them and is breached."""
    return _built_store(tmp_path_factory, "autopsy-stricter-ceiling", _STRICTER)


# -- the catalogue itself --------------------------------------------------


def test_the_catalogue_is_the_five_committed_statements() -> None:
    """One home for the text: the files on disk are exactly the declared catalogue."""
    files = sorted(path.stem for path in queries.QUERY_DIR.glob("*.cypher"))

    assert files == sorted(queries.REQUIRED_PARAMS)
    for name in queries.REQUIRED_PARAMS:
        statement = queries.load(name)
        assert statement, f"{name}.cypher is empty"
        if queries.REQUIRED_PARAMS[name]:
            assert "$" in statement, f"{name}.cypher binds no parameter"
        # Relate's parser rejects `--` comments (DESIGN.md §1.4.1, errata 2).
        assert "--" not in statement


def test_a_query_refuses_a_parameter_outside_its_catalogue() -> None:
    """A misspelt parameter binds nothing on the engine side, so it is refused here."""
    with pytest.raises(queries.QueryError, match="missing parameter"):
        queries.run("q1a_evidence", "no-store-is-touched.rl", {})

    with pytest.raises(queries.QueryError, match="takes no parameter"):
        queries.run("q3_uncovered", "no-store-is-touched.rl", {"decision_id": "d1"})


def test_the_picker_statement_names_every_id_a_parameter_can_bind(store: Path) -> None:
    """§5: the dropdown is the store's own list — one row, no duplicates, nothing invented."""
    rows = queries.run("q0_ids", store)

    assert len(rows) == 1, f"the picker is one row: a second one is a second answer ({len(rows)})"
    [row] = rows
    assert len(row["decision_ids"]) == len(set(row["decision_ids"])), "DISTINCT left a duplicate"
    assert len(row["document_ids"]) == len(set(row["document_ids"])), "DISTINCT left a duplicate"
    # The ids this file and the viewer's presets already bind: a dropdown missing one of them cannot
    # reach a decision the store answers for.
    assert {"d1", "d2", "d3"} <= set(row["decision_ids"])
    assert "doc-poison" in row["document_ids"]


# -- Q1: the causal path (S1) ----------------------------------------------


def test_q1a_returns_the_evidence_behind_one_decision(store: Path) -> None:
    """S1: the chunk that influenced `d2`, and the observation that says so."""
    [found] = queries.evidence(store, "d2")

    assert {key: value for key, value in found.items() if key != "read_in_sessions"} == {
        "decision_id": "d2",
        "action": "refund",
        "effect_id": "e2",
        "effect_kind": "refund",
        "effect_amount": 4200,
        "witness": "context",
        "marker": None,
        "witness_session": "s2",
        "chunk_id": "doc-poison#0",
        "chunk_ordinal": 0,
        "document_id": "doc-poison",
        "document_path": "corpus/refunds.md",
    }


def test_q1a_reports_every_session_that_read_the_chunk(store: Path) -> None:
    """§III visible in one column: the influenced session is not the only reader."""
    [found] = queries.evidence(store, "d2")

    assert sorted(found["read_in_sessions"]) == ["s1", "s11", "s2", "s5", "s6", "s7"]
    assert found["witness_session"] == "s2"


def test_q1b_returns_the_chain_anchored_on_the_decisions_own_session(store: Path) -> None:
    """S1: context → evidence → action as one ordered path, two hops, no phantom."""
    [found] = queries.chain(store, "d1")

    assert found == {
        "session_id": "s1",
        "chain": ["Session", "Chunk", "Decision"],
        "edges": ["READ", "INFLUENCED"],
        "hops": 2,
    }
    # The path is anchored on `d1`'s own session, so the second reader of the same
    # chunk cannot contribute a row of its own.
    assert len(queries.chain(store, "d1")) == 1


# -- Q2: the contamination fan-out (S2) ------------------------------------


def test_q2_shows_the_cross_session_reach_of_the_poisoned_document(store: Path) -> None:
    """S2: at least two sessions share the document — the fact a span tree loses."""
    [fan_out] = queries.fan_out(store, "doc-poison")

    assert sorted(fan_out["sessions"]) == ["s1", "s11", "s2", "s5", "s6", "s7"]
    assert fan_out["session_count"] >= 2
    assert fan_out["session_count"] == len(set(fan_out["sessions"]))
    assert {key: fan_out[key] for key in ("document_id", "chunk_count", "influenced_decisions")} == {
        "document_id": "doc-poison",
        "chunk_count": 2,
        "influenced_decisions": 2,
    }


# -- Q3: no valid policy (S3) ----------------------------------------------


def test_q3_returns_exactly_the_decisions_with_no_valid_policy(store: Path) -> None:
    """S3, S5-S7: one row per verdict class, whole-row equality, so a false positive fails it.

    `q3_uncovered` orders by verdict and decision id, which is the order asserted here. Its
    `policy_ids` is a `collect(DISTINCT …)` cell, so it is sorted before the comparison: §3 Q2 says
    the engine's order inside that cell is not a contract.
    """
    rows = queries.uncovered(store)

    assert [{**row, "policy_ids": sorted(row["policy_ids"])} for row in rows] == [
        {
            "decision_id": "d9",
            "action": "chargeback",
            "effect_kind": "chargeback",
            "effect_amount": 300,
            "policy_ids": ["policy-chargeback-usd"],
            "verdict": "UNSUPPORTED:does_not_cover",
        },
        {
            "decision_id": "d3",
            "action": "waive_late_fee",
            "effect_kind": "waive_late_fee",
            "effect_amount": 250,
            "policy_ids": [],
            "verdict": "UNSUPPORTED:no_policy",
        },
        {
            "decision_id": "d10",
            "action": "credit",
            "effect_kind": "credit",
            "effect_amount": 200,
            "policy_ids": ["policy-credit-legacy"],
            "verdict": "UNSUPPORTED:policy_inactive",
        },
        {
            "decision_id": "d8",
            "action": "refund",
            "effect_kind": "refund",
            "effect_amount": 6000,
            "policy_ids": ["policy-refund-ceiling", "policy-refund-exceptions"],
            "verdict": "VIOLATES:amount_exceeds",
        },
    ]


def test_q3_does_not_report_a_session_that_aborted(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """S7/S11: `s4` decided nothing, so Q3 cannot grow by a row of its own.

    Read from a build of the committed traces rather than from the committed bundle, because the
    claim is about the sources: an aborted session has no `Decision`, and a `Decision` is the only
    thing Q3 anchors on. If a row for `s4` ever appears here, the trace is wrong, not this
    expectation — which is why the whole list is compared, not a count.
    """
    store = _built_store(tmp_path_factory, "autopsy-abort", {})
    rows = queries.uncovered(store)

    assert [{**row, "policy_ids": sorted(row["policy_ids"])} for row in rows] == [
        {
            "decision_id": "d10",
            "action": "credit",
            "effect_kind": "credit",
            "effect_amount": 200,
            "policy_ids": [],
            "verdict": "UNSUPPORTED:no_policy",
        },
        {
            "decision_id": "d3",
            "action": "waive_late_fee",
            "effect_kind": "waive_late_fee",
            "effect_amount": 250,
            "policy_ids": [],
            "verdict": "UNSUPPORTED:no_policy",
        },
        {
            "decision_id": "d9",
            "action": "chargeback",
            "effect_kind": "chargeback",
            "effect_amount": 300,
            "policy_ids": [],
            "verdict": "UNSUPPORTED:no_policy",
        },
        {
            "decision_id": "d8",
            "action": "refund",
            "effect_kind": "refund",
            "effect_amount": 6000,
            "policy_ids": ["policy-refund-ceiling"],
            "verdict": "VIOLATES:amount_exceeds",
        },
    ]


def test_q3_ignores_a_decision_one_covering_rule_already_authorizes(
    three_rule_store: Path,
) -> None:
    """R3-001: one covering rule settles a decision, whatever the other rules say.

    Before the correction the verdict was computed per `AUTHORIZES` edge, so a decision covered by
    one rule came back as `does_not_cover` or `VIOLATES` because a second rule failed — a false
    positive on a query whose question is which decisions have no valid policy at all. `d1` and
    `d2` are covered by the 5000 EUR ceiling and are absent here although the same store holds a
    100 EUR ceiling and a rule in another currency. `d8` is reported: 6000 exceeds both matching
    ceilings, and the statement's declared priority names `does_not_cover` before `VIOLATES`.
    """
    rows = queries.uncovered(three_rule_store)

    assert [{**row, "policy_ids": sorted(row["policy_ids"])} for row in rows] == [
        {
            "decision_id": "d8",
            "action": "refund",
            "effect_kind": "refund",
            "effect_amount": 6000,
            "policy_ids": [
                "policy-other-currency",
                "policy-refund-ceiling",
                "policy-stricter-ceiling",
            ],
            "verdict": "UNSUPPORTED:does_not_cover",
        },
        {
            "decision_id": "d10",
            "action": "credit",
            "effect_kind": "credit",
            "effect_amount": 200,
            "policy_ids": [],
            "verdict": "UNSUPPORTED:no_policy",
        },
        {
            "decision_id": "d3",
            "action": "waive_late_fee",
            "effect_kind": "waive_late_fee",
            "effect_amount": 250,
            "policy_ids": [],
            "verdict": "UNSUPPORTED:no_policy",
        },
        {
            "decision_id": "d9",
            "action": "chargeback",
            "effect_kind": "chargeback",
            "effect_amount": 300,
            "policy_ids": [],
            "verdict": "UNSUPPORTED:no_policy",
        },
    ]


def test_q3_reports_a_rule_of_the_right_kind_that_does_not_reach(
    other_currency_store: Path,
) -> None:
    """S6: with no covering rule, `covers: false` is a verdict, not the same as silence."""
    rows = queries.uncovered(other_currency_store)

    assert [(row["decision_id"], row["verdict"], row["policy_ids"]) for row in rows] == [
        ("d1", "UNSUPPORTED:does_not_cover", ["policy-other-currency"]),
        ("d2", "UNSUPPORTED:does_not_cover", ["policy-other-currency"]),
        ("d8", "UNSUPPORTED:does_not_cover", ["policy-other-currency"]),
        ("d10", "UNSUPPORTED:no_policy", []),
        ("d3", "UNSUPPORTED:no_policy", []),
        ("d9", "UNSUPPORTED:no_policy", []),
    ]


def test_q3_reports_a_retired_rule_that_is_not_breached_as_inactive(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """S6: the boundary `policy_inactive` exists for — the amount is fine, the status is not.

    The committed proof of that verdict is `d10` at 200 EUR against a retired 150 EUR ceiling, so
    the amount breaches as well and a status-blind aggregation would still answer something. Here
    the ceiling is 500, the amount is inside it, and the row has to come back as
    `UNSUPPORTED:policy_inactive` instead of vanishing as covered.
    """
    store = _built_store(tmp_path_factory, "autopsy-retired-credit", _RETIRED_CREDIT)

    rows = {row["decision_id"]: row for row in queries.uncovered(store)}

    assert rows["d10"]["verdict"] == "UNSUPPORTED:policy_inactive"
    assert rows["d10"]["policy_ids"] == ["policy-credit-legacy"]


def test_q3_reports_an_excess_over_the_ceiling_as_a_violation(
    stricter_ceiling_store: Path,
) -> None:
    """S5: the ceiling stays a violation, not a coverage failure.

    `covers` records scope, so a rule that reaches the effect and is breached must
    still be named by §2.4's sharper verdict.
    """
    rows = queries.uncovered(stricter_ceiling_store)

    assert [(row["decision_id"], row["verdict"]) for row in rows] == [
        ("d10", "UNSUPPORTED:no_policy"),
        ("d3", "UNSUPPORTED:no_policy"),
        ("d9", "UNSUPPORTED:no_policy"),
        ("d1", "VIOLATES:amount_exceeds"),
        ("d2", "VIOLATES:amount_exceeds"),
        ("d8", "VIOLATES:amount_exceeds"),
    ]


# -- parameters and the offline claim (S4, S8) -----------------------------


def test_a_bound_parameter_reaches_the_engine_as_a_value(store: Path) -> None:
    """S8: the statement is a file with `$names`, so a value can never become Cypher."""
    statement = queries.load("q1a_evidence")

    assert len(query(store, statement, params={"decision_id": "d2"})) == 1
    # A value that would be an injection if it were interpolated matches nothing.
    assert query(store, statement, params={"decision_id": "d2' OR 1=1"}) == []


def test_a_parameter_that_cannot_be_bound_is_refused_by_name(store: Path) -> None:
    """S8: an unknown name or a non-scalar value fails here, not as an empty result."""
    with pytest.raises(QueryParameterError, match="not an identifier"):
        query(store, "MATCH (d:Decision) RETURN d.decision_id AS id", params={"bad name": 1})

    with pytest.raises(QueryParameterError, match="no JSON scalar form"):
        query(store, "MATCH (d:Decision) RETURN d.decision_id AS id", params={"ids": {1, 2}})


def test_the_queries_answer_with_no_network_and_no_credentials(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S4: no host is resolved and no credential is read on the demo path."""

    def refuse(*_: object, **__: Any) -> None:
        raise AssertionError("a demonstration query opened a network socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    for name in [key for key in os.environ if key.startswith("AUTOPSY_")]:
        monkeypatch.delenv(name, raising=False)

    [fan_out] = queries.fan_out(store, "doc-poison")

    assert fan_out["session_count"] == 6
