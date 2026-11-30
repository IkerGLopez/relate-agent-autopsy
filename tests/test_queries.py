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
- **The two coverage verdicts beyond the committed data need their own store.**
  The committed three sessions produce no `covers: false` and no ceiling breach,
  so a temporary store is built from the committed traces with three rules: one
  covering, one in another currency, one with a ceiling below both refunds. One
  build serves both tests, and a red here can never explain a green above.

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


def _three_rules(directory: Path) -> Path:
    """The committed rule plus two that reach differently, in a temporary file."""
    committed = json.loads(POLICIES_PATH.read_text(encoding="utf-8"))["policies"][0]
    variants = [
        dict(committed),
        dict(
            committed,
            policy_id="policy-stricter-ceiling",
            title="Stricter refund ceiling",
            max_amount=100,
        ),
        dict(
            committed,
            policy_id="policy-other-currency",
            title="Refund ceiling in another currency",
            currency="USD",
        ),
    ]
    path = directory / "policies.json"
    path.write_text(json.dumps({"policies": variants}, indent=2) + "\n", encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def three_rule_store(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One build of the committed traces under three rules (§2.4's other verdicts)."""
    _require_binary()
    directory = tmp_path_factory.mktemp("autopsy-three-rules")
    bundle = directory / "autopsy.rl"
    build_store(TRACES_DIR, CORPUS_DIR, _three_rules(directory), bundle)
    return bundle


# -- the catalogue itself --------------------------------------------------


def test_the_catalogue_is_the_four_committed_statements() -> None:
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

    assert sorted(found["read_in_sessions"]) == ["s1", "s2"]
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

    assert sorted(fan_out["sessions"]) == ["s1", "s2"]
    assert fan_out["session_count"] >= 2
    assert fan_out["session_count"] == len(set(fan_out["sessions"]))
    assert {key: fan_out[key] for key in ("document_id", "chunk_count", "influenced_decisions")} == {
        "document_id": "doc-poison",
        "chunk_count": 1,
        "influenced_decisions": 2,
    }


# -- Q3: no valid policy (S3) ----------------------------------------------


def test_q3_returns_exactly_the_decision_with_no_policy(store: Path) -> None:
    """S3: one row, whole-row equality, so a single false positive fails it."""
    assert queries.uncovered(store) == [
        {
            "decision_id": "d3",
            "action": "waive_late_fee",
            "effect_kind": "waive_late_fee",
            "effect_amount": 250,
            "policy_id": None,
            "verdict": "UNSUPPORTED:no_policy",
        }
    ]


def test_q3_reports_a_rule_of_the_right_kind_that_does_not_reach(three_rule_store: Path) -> None:
    """S6: `covers: false` is a verdict, not the same silence as no rule at all."""
    reached = {
        row["decision_id"]: row["verdict"]
        for row in queries.uncovered(three_rule_store)
        if row["policy_id"] == "policy-other-currency"
    }

    assert reached == {
        "d1": "UNSUPPORTED:does_not_cover",
        "d2": "UNSUPPORTED:does_not_cover",
    }


def test_q3_reports_an_excess_over_the_ceiling_as_a_violation(three_rule_store: Path) -> None:
    """S5: the ceiling stays a violation, not a coverage failure.

    `covers` records scope, so a rule that reaches the effect and is breached must
    still be named by §2.4's sharper verdict.
    """
    exceeded = {
        row["decision_id"]: row["verdict"]
        for row in queries.uncovered(three_rule_store)
        if row["policy_id"] == "policy-stricter-ceiling"
    }

    assert exceeded == {"d1": "VIOLATES:amount_exceeds", "d2": "VIOLATES:amount_exceeds"}


def test_q3_never_reports_a_rule_that_covers(three_rule_store: Path) -> None:
    """S3's negative side: the covering rule contributes no row at all."""
    rows = queries.uncovered(three_rule_store)

    assert [row for row in rows if row["policy_id"] == "policy-refund-ceiling"] == []
    assert sorted((row["decision_id"], row["policy_id"], row["verdict"]) for row in rows) == [
        ("d1", "policy-other-currency", "UNSUPPORTED:does_not_cover"),
        ("d1", "policy-stricter-ceiling", "VIOLATES:amount_exceeds"),
        ("d2", "policy-other-currency", "UNSUPPORTED:does_not_cover"),
        ("d2", "policy-stricter-ceiling", "VIOLATES:amount_exceeds"),
        ("d3", None, "UNSUPPORTED:no_policy"),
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

    assert fan_out["session_count"] == 2
