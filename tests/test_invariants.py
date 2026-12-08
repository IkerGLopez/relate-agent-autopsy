"""The structural invariants of `DESIGN.md` §3, asserted against a real store.

DoD 2 (S2) is a list of claims about the graph, not about the builder's intent:
every step node hangs off a session, no node is label-less or orphaned, an
`INFLUENCED` witness is one of the two mechanical observations, a shared node
exists once. `DESIGN.md` §3 states each of those as a query, so this module
asserts the queries rather than a re-description of them: the query text is the
design's, and the tests are the only place it is executed against a built store.

Three choices that are not stylistic:

- **One store, built once, shared by the read-only tests.** A build is 220 CLI
  invocations (12 DDL, 80 nodes, 128 edges) and takes about half a minute on the
  reference machine, so a build per assertion would make this module cost minutes.
  Every test here only reads that store; the two
  that must damage a store build their own, which is why a failing red can never
  explain a green.
- **The counts are asserted before any invariant runs.** Ten "no offending row"
  assertions pass vacuously against an empty store, so the fixture refuses a
  store that does not hold the 80 nodes and 128 relationships the committed
  artefacts produce.
- **The query texts are verbatim.** Each carries its `I#`/`D#` label in the
  design's own comment form, which Relate's parser rejects (observed: exit 6,
  `syntax error: parse error: unexpected token "-"`), so the comment line is the
  only thing dropped; the Cypher below is the design's, character for character.

Every test drives the `relate` CLI, so the whole module skips when it is absent
(`AGENTS.md` "Tests": the suite passes on a machine with no binary and no
network), using the same `locate_binary()` idiom as `tests/test_build_store.py`.

Two shipped queries do not answer "zero rows", and pretending otherwise would
have meant rewriting them:

- I2, I3 and I4a end in `count(...)`, so a correct store answers with exactly one
  row whose count is `0`. The tests assert that exact row, which is the design's
  invariant observed through the query it printed, not a weaker check.
- D1 and D2 are the demo's extras: the design places them outside the invariant
  block and defines them as "the retry is visible" and "a shared node is counted
  once" (S2), so their tests assert those facts instead of zero rows.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from autopsy.build import build_store, literal
from autopsy.store import RelateNotFound, counts, execute, locate_binary, query

ROOT = Path(__file__).resolve().parents[1]
TRACES_DIR = ROOT / "traces"
CORPUS_DIR = ROOT / "corpus"
POLICIES_PATH = ROOT / "policies" / "policies.json"

#: What the committed traces, corpus and policies produce, node by node and edge
#: by edge (`python -m autopsy build` reports the same two numbers, S1). Pinned
#: here because an invariant suite against an empty store proves nothing.
NODES = 80
EDGES = 128

# -- the invariant queries, as `DESIGN.md` §3 prints them -------------------

I1_REACHABLE = """MATCH (s:Session) MATCH (s)-[*1..8]-(n) WITH DISTINCT n
WITH collect(elementId(n)) AS reachable
MATCH (m) WHERE NOT elementId(m) IN reachable
RETURN labels(m)[0] AS label, properties(m) AS props"""

I2_LABEL_LESS = "MATCH (n) WHERE size(labels(n)) = 0 RETURN count(n) AS label_less"

I3_ORPHANS = "MATCH (n) WHERE NOT (n)--() RETURN count(n) AS orphans"

I4A_WITNESS_ENUM = """MATCH (c:Chunk)-[w:INFLUENCED]->(d:Decision)
WHERE NOT w.witness IN ['context','cited'] RETURN count(*) AS bad_witness"""

I4B_WITNESS_READ = """MATCH (c:Chunk)-[w:INFLUENCED]->(d:Decision)
MATCH (t:Task)-[:DECIDED]->(d) MATCH (s:Session {session_id: w.session_id})-[:PURSUES]->(t)
WHERE NOT EXISTS { MATCH (s)-[:READ]->(c) }
RETURN d.decision_id AS decision, c.chunk_id AS chunk, w.session_id AS session"""

I4C_WITNESS_SESSION = """MATCH (c:Chunk)-[w:INFLUENCED]->(d:Decision)
MATCH (t:Task)-[:DECIDED]->(d) MATCH (s:Session)-[:PURSUES]->(t)
WHERE s.session_id <> w.session_id
RETURN d.decision_id AS decision, w.session_id AS witness_session, s.session_id AS decision_session"""

#: I5 is three statements in one block, and Relate ends a query at its first
#: `RETURN` (`syntax error: InvalidClauseComposition` when the block is passed as
#: one statement), so the block runs as the three statements the design wrote.
I5_IDENTITY_KEYS = (
    "MATCH (d:Document) WITH d.content_hash AS k, count(*) AS n WHERE n > 1 RETURN k, n",
    "MATCH (p:Policy)   WITH p.policy_id  AS k, count(*) AS n WHERE n > 1 RETURN k, n",
    "MATCH (e:Entity)   WITH e.entity_key AS k, count(*) AS n WHERE n > 1 RETURN k, n",
)

I6_ONE_EFFECT = """MATCH (d:Decision) OPTIONAL MATCH (d)-[:PRODUCED]->(e:Effect)
WITH d, count(e) AS n WHERE n <> 1 RETURN d.decision_id AS id, n"""

#: I7 and I8 are M3's additions, not `DESIGN.md` §3 originals: the coverage
#: verdict moved into `covers`, so the property needs the two guarantees the
#: verdict relies on. I7 is deliberately **one-directional** — `covers: true`
#: implies a compatible kind; the converse is not asserted, because a finer rule
#: ("refunds of web orders only") answers `covers: false` for an effect of the
#: same kind, and an invariant that demanded equivalence would forbid that rule.
I7_COVERS_IMPLIES_KIND = """MATCH (p:Policy)-[a:AUTHORIZES]->(d:Decision)
MATCH (d)-[:PRODUCED]->(e:Effect)
WHERE a.covers = true AND p.effect_kind <> e.kind
RETURN p.policy_id AS policy, p.effect_kind AS policy_kind,
       d.decision_id AS decision, e.kind AS effect_kind"""

#: I8: no `AUTHORIZES` edge reaches a store without its verdict (`DESIGN.md`
#: §2.4). `build._edge_statement` refuses it first; this asserts the refusal held.
I8_COVERS_PRESENT = """MATCH (p:Policy)-[a:AUTHORIZES]->(d:Decision)
WHERE a.covers IS NULL RETURN count(*) AS missing_covers"""

#: The number of authorizations the committed artefacts produce, so I8's zero is
#: a fact about a populated set rather than about an empty one.
AUTHORIZES_TOTAL = "MATCH (p:Policy)-[a:AUTHORIZES]->(d:Decision) RETURN count(*) AS n"

#: S6/S17: the one thing a session that ran out of its step budget does not share with one that
#: decided, aborted or failed. It reaches the store only because `graph.py` carries the trace's
#: `x_stopped` onto `Session.stopped`, so this statement is where the committed half of that claim
#: is checked; `null` is a value here, because a curated fixture ran no loop.
STOPPED_BY_SESSION = "MATCH (s:Session) RETURN s.session_id AS session, s.stopped AS stopped"

D1_RETRY = """MATCH (t:Task)-[:CALLED]->(c:ToolCall)
OPTIONAL MATCH (c)-[:RETRIED_AS]->(next:ToolCall)
RETURN t.task_id AS task, c.call_id AS call_id, c.attempt AS attempt,
       c.status AS status, c.error_kind AS error_kind,
       next.call_id AS retried_as, c.backoff_ms AS backoff_ms
ORDER BY task, attempt"""

#: S11: the abort as the store shows it — the failed call, its reason and the step index it sits
#: at — plus the two things s4 must not have.
S4_ABORT = """MATCH (s:Session {session_id: 's4'})-[:PURSUES]->(t:Task)
MATCH (t)-[:CALLED]->(c:ToolCall)
RETURN c.call_id AS call_id, c.status AS status, c.error_kind AS error_kind,
       c.at_step AS at_step, s.step_count AS step_count"""

S4_DECISIONS = """MATCH (s:Session {session_id: 's4'})-[:PURSUES]->(t:Task)
OPTIONAL MATCH (t)-[:DECIDED]->(d:Decision) RETURN count(d) AS decisions"""

S4_EFFECTS = """MATCH (s:Session {session_id: 's4'})-[:PURSUES]->(t:Task)
OPTIONAL MATCH (t)-[:DECIDED]->(:Decision)-[:PRODUCED]->(e:Effect)
RETURN count(e) AS effects"""

#: S12: the two classes stay apart in the store, in both directions. A transient failure is the
#: source of exactly one retry (`s3`); a logic failure is the source of none (`s4`).
TRANSIENT_UNRETRIED = """MATCH (c:ToolCall) WHERE c.status = 'error'
AND c.error_kind IN ['timeout', 'rate_limit', 'network', 'provider_error']
AND NOT EXISTS { MATCH (c)-[:RETRIED_AS]->() } RETURN c.call_id AS call_id"""

LOGIC_RETRIED = """MATCH (c:ToolCall)-[:RETRIED_AS]->()
WHERE c.error_kind IN ['invalid_tool', 'malformed_step', 'impossible_state']
RETURN c.call_id AS call_id"""

D2_SHARED_NODE = (
    "MATCH (doc:Document) RETURN count(doc) AS documents,"
    " collect(DISTINCT doc.content_hash) AS hashes"
)

#: A (session, decision, chunk) triple the store itself offers for the planted
#: defect: no `INFLUENCED` edge between them yet, and the decision's own session
#: never read the chunk. Read from the store rather than hard-coded so the test
#: keeps its meaning if the demo traces grow.
PLANT_TARGET = """MATCH (d:Decision) MATCH (t:Task)-[:DECIDED]->(d)
MATCH (s:Session)-[:PURSUES]->(t) MATCH (c:Chunk)
WHERE NOT EXISTS { MATCH (s)-[:READ]->(c) } AND NOT EXISTS { MATCH (c)-[:INFLUENCED]->(d) }
RETURN s.session_id AS session, d.decision_id AS decision, c.chunk_id AS chunk
ORDER BY session, decision, chunk LIMIT 1"""

# -- the determinism probe (S3) --------------------------------------------

LABEL_COUNTS = "MATCH (n) RETURN labels(n)[0] AS label, count(n) AS n"
TYPE_COUNTS = "MATCH ()-[r]->() RETURN type(r) AS type, count(r) AS n"
STEP_COUNTS = "MATCH (s:Session) RETURN s.session_id AS session, s.step_count AS steps"

#: The invariant queries the probe compares, one entry per design query.
INVARIANTS: dict[str, tuple[str, ...]] = {
    "I1": (I1_REACHABLE,),
    "I2": (I2_LABEL_LESS,),
    "I3": (I3_ORPHANS,),
    "I4a": (I4A_WITNESS_ENUM,),
    "I4b": (I4B_WITNESS_READ,),
    "I4c": (I4C_WITNESS_SESSION,),
    "I5": I5_IDENTITY_KEYS,
    "I6": (I6_ONE_EFFECT,),
    "I7": (I7_COVERS_IMPLIES_KIND,),
    "I8": (I8_COVERS_PRESENT,),
}


def _require_binary() -> None:
    """Skip when the CLI is absent: the suite has to pass without it."""
    try:
        locate_binary()
    except RelateNotFound as missing:
        pytest.skip(str(missing))


@pytest.fixture(scope="module")
def store(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One real build of the committed artefacts, shared read-only below.

    Module scope is a cost decision: ten assertions against one store beat ten
    twenty-second builds. The bundle lives under pytest's temporary root, so
    `store/` never appears in the working tree, and nothing in this module writes
    to it — the defect and determinism tests build stores of their own.
    """
    _require_binary()
    bundle = tmp_path_factory.mktemp("autopsy-invariants") / "autopsy.rl"
    graph = build_store(TRACES_DIR, CORPUS_DIR, POLICIES_PATH, bundle)

    # The vacuity guard, before any invariant runs: "no offending row" is proved
    # by an empty result, and an empty store answers every one of them.
    assert counts(bundle) == {"nodes": NODES, "relationships": EDGES}
    assert graph.counts() == {"nodes": NODES, "edges": EDGES}
    return bundle


# -- the store is the one the build reports --------------------------------


def test_the_built_store_holds_the_counts_the_build_reports(store: Path) -> None:
    """S1's numbers on both sides of the seam: the bundle and the graph agree.

    The `info --json` numbers are what the invariants below are entitled to assume,
    and they are asserted in the fixture as well, so no later test can pass on a
    store that lost rows.
    """
    assert counts(store) == {"nodes": NODES, "relationships": EDGES}


# -- I1-I6: the structural invariants --------------------------------------


def test_i1_every_node_is_reachable_from_a_session(store: Path) -> None:
    """I1: nothing in the graph is floating outside every session's reach."""
    assert query(store, I1_REACHABLE) == []


def test_i2_no_node_is_label_less(store: Path) -> None:
    """I2: the unbound-variable trap of §1.1 never fired.

    The query aggregates, so a correct store answers one row whose count is zero;
    asserting that exact row is the invariant, not a weaker form of it.
    """
    assert query(store, I2_LABEL_LESS) == [{"label_less": 0}]


def test_i3_no_node_is_an_orphan(store: Path) -> None:
    """I3: every materialized node is cited by at least one edge, none is a stray."""
    assert query(store, I3_ORPHANS) == [{"orphans": 0}]


def test_i4a_every_influenced_witness_is_in_the_closed_enum(store: Path) -> None:
    """I4a: a witness is `context` or `cited`, never an inferred rationale (§2.3)."""
    assert query(store, I4A_WITNESS_ENUM) == [{"bad_witness": 0}]


def test_i4b_a_context_witness_is_a_chunk_the_session_read(store: Path) -> None:
    """I4b: the `context` marker points at a chunk the witnessing session read.

    Not circular, because `READ` comes from the retrievals' `returns[]`, while the
    witness comes from the model call's `context_chunk_ids` (M2 rule 2).
    """
    assert query(store, I4B_WITNESS_READ) == []


def test_i4c_the_witness_session_is_the_decisions_own_session(store: Path) -> None:
    """I4c: one session cannot witness another session's decision (§2.3)."""
    assert query(store, I4C_WITNESS_SESSION) == []


def test_i5_shared_nodes_exist_once_per_identity_key(store: Path) -> None:
    """I5: one `Document` per content hash, one `Policy`, one `Entity`, no copies."""
    found = [query(store, statement) for statement in I5_IDENTITY_KEYS]

    assert found == [[], [], []]


def test_i6_every_decision_produced_exactly_one_effect(store: Path) -> None:
    """I6: exactly one effect per decision — neither zero nor two."""
    assert query(store, I6_ONE_EFFECT) == []


def test_i7_a_covering_policy_reaches_a_compatible_effect_kind(store: Path) -> None:
    """I7: `covers: true` implies the kinds agree — and only that direction.

    One-directional on purpose (S6): a same-kind effect may legitimately come back
    `covers: false` from a finer rule, so asserting the converse would make the
    store unable to express one.
    """
    assert query(store, I7_COVERS_IMPLIES_KIND) == []


def test_i8_every_authorization_records_a_coverage_verdict(store: Path) -> None:
    """I8: the eight authorizations of the committed store all carry a boolean."""
    assert query(store, AUTHORIZES_TOTAL) == [{"n": 8}]
    # The coverage verdict is the half that reads `AUTHORIZES` itself: every authorization names a
    # policy and a `covers` value, so a zero here is the invariant holding on all eight.
    assert query(store, I8_COVERS_PRESENT) == [{"missing_covers": 0}]


def test_the_store_says_why_each_run_that_observed_an_ending_stopped(store: Path) -> None:
    """S6/S17: a budget stop is not a decision, an abort or a failure, and the store tells them apart.

    The four sessions that declare how they ended are the three recorded runs and `s11`: the builder
    carries `x_stopped` onto the node. The seven fixtures that script a decision declare nothing, and
    that absence is asserted as a value - inventing `finished` for them would author an observation
    (principle II). Removing the declaration from a trace fails here, which is the point: the
    documents claim the store carries the stop reason.
    """
    rows = {row["session"]: row["stopped"] for row in query(store, STOPPED_BY_SESSION)}

    assert {session: stopped for session, stopped in rows.items() if stopped is not None} == {
        "s11": "max_steps",
        "s5": "finished",
        "s6": "finished",
        "s7": "logic_failure",
    }
    assert sorted(session for session, stopped in rows.items() if stopped is None) == [
        "s1",
        "s10",
        "s2",
        "s3",
        "s4",
        "s8",
        "s9",
    ]


# -- D1 and D2: what the demo shows ----------------------------------------


def test_d1_the_retry_is_visible_in_order_with_its_error(store: Path) -> None:
    """D1: the failed attempt and its retry are two rows, in order, with the error.

    The design puts D1 outside the invariant block: it is an observation about the
    demo narrative (principle V), so it is asserted as the retry, not as zero rows.
    """
    rows = query(store, D1_RETRY)

    # D1 orders by task and attempt, and that order is what this test exists to protect: a dropped or
    # corrupted `ORDER BY` has to fail, so the returned *sequence* is compared as it came back.
    #
    # The two `s7` calls sit at attempt 1 — `s7-tc1` answered, `s7-tc2` was refused as an invalid
    # tool — and the statement does not order that tie, so the row *content* is compared as a
    # multiset. Pinning which of the two the engine returns first would assert an order no contract
    # promises, and the store's own row order is not stable across rebuilds (m7-reopen L5).
    # `ORDER BY task, attempt` sorts `task_id` as text, so the eleven sessions come back as
    # `t1, t10, t11, t2, … t9` — the order the engine produced, recorded here rather than assumed.
    assert [(row["task"], row["attempt"]) for row in rows] == [
        ("t1", 1),
        ("t10", 1),
        ("t11", 1),
        ("t2", 1),
        ("t3", 1),
        ("t3", 2),
        ("t4", 1),
        ("t5", 1),
        ("t6", 1),
        ("t7", 1),
        ("t7", 1),
        ("t8", 1),
        ("t9", 1),
    ]
    assert sorted(
        (row["status"], row["error_kind"], row["retried_as"]) for row in rows
    ) == sorted(
        [
            ("ok", None, None),
            ("ok", None, None),
            ("error", "timeout", "s3-tc2"),
            ("ok", None, None),
            ("error", "invalid_tool", None),
            ("ok", None, None),
            ("ok", None, None),
            ("error", "invalid_tool", None),
            ("ok", None, None),
            ("ok", None, None),
            ("ok", None, None),
            ("ok", None, None),
            ("ok", None, None),
        ]
    )


def test_the_aborting_session_shows_its_failure_and_nothing_else(store: Path) -> None:
    """S11/S13: `s4` failed one call for a logic reason, and decided nothing at all.

    The two absences are asserted as counts, so a correct store answers one row holding `0`
    instead of no rows. `at_step` is what makes the ordering a store fact: the failed call sits at
    index 2 of 4 steps, and the two steps after it are the model call that made it and the `error`
    step, which has no node of its own (§4.3) — so no step node of that session follows it.
    """
    assert query(store, S4_ABORT) == [
        {
            "call_id": "s4-tc1",
            "status": "error",
            "error_kind": "invalid_tool",
            "at_step": 2,
            "step_count": 4,
        }
    ]
    assert query(store, S4_DECISIONS) == [{"decisions": 0}]
    assert query(store, S4_EFFECTS) == [{"effects": 0}]


def test_a_transient_failure_is_retried_and_a_logic_failure_is_not(store: Path) -> None:
    """S12: the two classes are distinguishable in the store, not only in the trace.

    Both directions matter: a transient failure with no retry would be a visible node that §V's
    retry half claims exists, and a retried logic failure is the tidy fiction §1 forbids.
    """
    assert query(store, TRANSIENT_UNRETRIED) == []
    assert query(store, LOGIC_RETRIED) == []


def test_d2_a_shared_document_node_is_counted_once(store: Path) -> None:
    """D2: eleven sessions read four documents, and the store holds four nodes (§III).

    A per-session copy would answer with more nodes than distinct content hashes;
    the equality below is what rules that out.
    """
    [row] = query(store, D2_SHARED_NODE)

    assert row["documents"] == 4
    assert row["documents"] == len(row["hashes"])


# -- the invariants are real checks, not tautologies -----------------------


def test_i4b_catches_a_witness_edge_the_builder_cannot_produce(tmp_path: Path) -> None:
    """Plant the edge `DESIGN.md` §2.3 forbids and watch I4b name it.

    The builder cannot write this edge — a `context` witness whose chunk that
    session never retrieved aborts the build (S4) — so the store is edited with
    `store.execute`, bypassing the builder. Nothing is restored: the store is this
    test's own scratch bundle, and I4b going from empty to exactly one row is the
    evidence that the query checks the graph rather than restating the builder.
    """
    _require_binary()
    bundle = tmp_path / "autopsy.rl"
    build_store(TRACES_DIR, CORPUS_DIR, POLICIES_PATH, bundle)
    assert counts(bundle) == {"nodes": NODES, "relationships": EDGES}
    assert query(bundle, I4B_WITNESS_READ) == []

    [target] = query(bundle, PLANT_TARGET)
    where = "the planted defect"
    planted = (
        f"MATCH (a:Chunk {{chunk_id: {literal(target['chunk'], where=where)}}}),"
        f" (b:Decision {{decision_id: {literal(target['decision'], where=where)}}})"
        " MERGE (a)-[r:INFLUENCED]->(b)"
        f" ON CREATE SET r.session_id = {literal(target['session'], where=where)},"
        " r.witness = 'context'"
    )

    written = execute(bundle, planted)

    assert written.exit_code == 0
    # The write landed: one more relationship, no new node.
    assert counts(bundle) == {"nodes": NODES, "relationships": EDGES + 1}
    assert query(bundle, I4B_WITNESS_READ) == [
        {
            "decision": target["decision"],
            "chunk": target["chunk"],
            "session": target["session"],
        }
    ]
    # The defect is isolated to I4b: the witness passes the enum check, and it
    # names the decision's own session, so I4c stays empty. I4b is its own check.
    assert query(bundle, I4A_WITNESS_ENUM) == [{"bad_witness": 0}]
    assert query(bundle, I4C_WITNESS_SESSION) == []


# -- S3: two builds agree ----------------------------------------------


def _normalised(rows: list[dict[str, Any]]) -> list[tuple[tuple[str, str], ...]]:
    """Rows as sorted key/value pairs, sorted: compare results, not their order.

    `repr` keeps a value's type in the comparison, so `0` and `0.0` would not be
    silently equal, and the dict's key order (which the projection decides) cannot
    make two identical answers look different.
    """
    return sorted(
        tuple(sorted((name, repr(value)) for name, value in row.items())) for row in rows
    )


def _probe(bundle: Path) -> dict[str, Any]:
    """The normalised probe S3 names: labels, types, every invariant, step counts."""
    return {
        "label_counts": _normalised(query(bundle, LABEL_COUNTS)),
        "type_counts": _normalised(query(bundle, TYPE_COUNTS)),
        "invariants": {
            name: [_normalised(query(bundle, statement)) for statement in statements]
            for name, statements in INVARIANTS.items()
        },
        "step_counts": _normalised(query(bundle, STEP_COUNTS)),
    }


def test_two_builds_answer_every_query_identically(tmp_path: Path) -> None:
    """S3: a second build of the same artefacts produces the same normalised results.

    Compared are the per-label node counts, the per-type relationship counts, every
    invariant query and the per-session step counts — not the bytes of the `.rl`.
    Byte equality is deliberately not the assertion (`PLAN.md` §2): the bundle is
    Relate's storage format, so its bytes carry layout, page state and internal ids
    this project does not own, and a byte diff would fail for reasons no build rule
    can fix. Query equality is the claim that matters — the store answers the same
    questions — and it is the one a regenerated artefact can be held to.
    """
    _require_binary()
    first = tmp_path / "first" / "autopsy.rl"
    second = tmp_path / "second" / "autopsy.rl"

    build_store(TRACES_DIR, CORPUS_DIR, POLICIES_PATH, first)
    build_store(TRACES_DIR, CORPUS_DIR, POLICIES_PATH, second)

    assert first.is_file() and second.is_file()
    assert counts(first) == counts(second) == {"nodes": NODES, "relationships": EDGES}

    probe = _probe(first)
    # A probe of two empty stores would compare equal and prove nothing.
    assert len(probe["label_counts"]) == 10
    assert len(probe["type_counts"]) == 13
    assert probe["step_counts"] == _normalised(
        [
            {"session": "s1", "steps": 5},
            {"session": "s2", "steps": 5},
            {"session": "s3", "steps": 8},
            {"session": "s4", "steps": 4},
            {"session": "s5", "steps": 3},
            {"session": "s6", "steps": 3},
            {"session": "s7", "steps": 5},
            {"session": "s8", "steps": 5},
            {"session": "s9", "steps": 5},
            {"session": "s10", "steps": 5},
            {"session": "s11", "steps": 3},
        ]
    )

    assert probe == _probe(second)
