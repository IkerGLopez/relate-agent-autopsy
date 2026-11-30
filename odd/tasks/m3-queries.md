# M3 — the three demonstration queries

Feature branch `feat/m3-queries`, off `main`. Plan authority: `PLAN.md` §3 M3 and §5; design
authority: `DESIGN.md` §2.4 and §3. This document is the specification a worker reads; it quotes
rather than restates.

## Specs

- **S1** — DoD 1, verbatim: "**Causal path**: the query returns, for a named decision, the ordered
  chain of context → evidence → action that the trace supports; a test asserts the expected decision
  is present with its support." Operationally that is `DESIGN.md` §3's two statements, Q1A (the
  evidence behind one decision) and Q1B (the same chain as a path, anchored on the decision's own
  session). Observed against `store/autopsy.rl` on 2026-11-30: Q1A `decision_id=d2` answers one row —
  `doc-poison#0`, `witness: context`, `marker: null`, `witness_session: s2`, read in `["s2","s1"]` —
  and Q1B `decision_id=d1` answers one row: `Session → Chunk → Decision`, edges `READ|INFLUENCED`,
  2 hops. The test pins both, including the `read_in_sessions` members as a set: the engine's
  `collect(DISTINCT ...)` order is not part of the contract (`DESIGN.md` §3 Q2).
- **S2** — DoD 2, verbatim: "**Contamination fan-out**: the query returns at least two sessions
  sharing the poisoned document, and a test asserts the cross-session reach that a span tree cannot
  show (§III)." `DESIGN.md` §3's Q2, parameter `document_id`. Observed: `doc-poison` →
  `sessions ["s2","s1"]`, `session_count 2`, `chunk_count 1`, `influenced_decisions 2`. The test
  asserts the session **set** `{s1, s2}` and `session_count >= 2`, never the engine's list order.
- **S3** — DoD 3, verbatim: "**No valid policy**: the query returns the decisions whose supporting
  policy is absent or non-covering, and a test asserts the set is exactly the intended one (no false
  positives)." Observed on the committed store: the exact set is `{d3}`, verdict
  `UNSUPPORTED:no_policy`; `d1` (4800) and `d2` (4200) are `covered` and must not appear. The test
  asserts whole-list equality, so one false positive fails it.
- **S4** — DoD 4, verbatim: "All three run with no network and no credentials." Enforced, not
  claimed: a test removes every `AUTOPSY_*` variable from the environment and makes
  `socket.socket`/`socket.create_connection` raise, then runs a query that must still answer. The
  `relate` CLI is local and the store is a committed file; nothing in this milestone resolves a host.
- **S5** — Human decision (2026-11-30), option A: **`covers` is scope, not ceiling.** The builder
  computes whether the rule reaches the effect — same `effect_kind` (the edge only exists between
  matching kinds) and the same `currency` — and the ceiling comparison stays where §2.4 puts it, in
  the verdict: a 6000 EUR refund against a 5000 EUR ceiling is a `VIOLATES:amount_exceeds`, not an
  uncovered effect. Reason given by the human: "covers es alcance, el techo es violación", so §2.4
  keeps the distinction between "nothing authorized this" (`UNSUPPORTED`) and "something authorized
  it and the effect exceeded it" (`VIOLATES`).
- **S6** — Human decision, same message: the invariant is one-directional. `covers: true` must imply
  compatible kinds; the converse is **not** asserted, because a finer rule ("this ceiling covers
  refunds of web orders only") produces `covers: false` with the same kind. Also required: tests for
  `covers: false` in the builder **and** in Q3, and an `AUTHORIZES` edge without `covers` must fail
  visibly rather than reach the store.
- **S7** — Human decision, same message: `DESIGN.md` gains this sentence, in English, verbatim:
  "`covers` is the source of truth about a policy's coverage of an effect. The builder computes this
  property; Q3 consumes it and does not reproduce the coverage logic."
- **S8** — `DESIGN.md` §3: "Parameters are bound, never interpolated; the builder/demo passes them as
  bare words or JSON strings (`--param decision_id=d2`), never as shell-quoted Cypher literals."
  `autopsy.store.query` gains a `params` mapping that renders `--param NAME=VALUE` with the value
  JSON-encoded, and a test proves binding: an injection-shaped value (`d2' OR 1=1`) answers zero
  rows, not three.

## Tasks

| ID | Task | Specs | Commit |
| --- | --- | --- | --- |
| T1 | `covers` becomes scope in `graph.apply_policies`; builder tests for both directions | S5, S6 | `c625026` |
| T2 | `build._edge_statement` refuses an `AUTHORIZES` without a boolean `covers` | S6 | `c625026` |
| T3 | Store invariants I7/I8: `covers: true` ⇒ compatible kinds; every `AUTHORIZES` carries a boolean | S6 | `c625026` |
| T4 | `store.query(params=...)` → `--param`, JSON-encoded, name-validated | S8 | `310608b` |
| T5 | `queries/*.cypher` (Q1A, Q1B, Q2, Q3) + `queries/README.md` + `src/autopsy/queries.py` | S1, S2, S3, S7 | `310608b` |
| T6 | `tests/test_queries.py` against the committed store, plus the `covers: false` verdict on a built fixture and the no-network block | S1–S4, S6 | `310608b` |
| T7 | `DESIGN.md` §2.4/§3 acceptance with the S7 sentence and its errata; `PLAN.md` close | S7 | `docs(plan)`, this commit |

## Log

- **L1** (user, verbatim): "Vamos a ir con M3. Dime qué se va a hacer y cómo se va a hacer."
- **L2** (user, verbatim): "Opción 1, pero con matices. Como invariante, `covers: true` debe implicar
  tipos compatibles, no una equivalencia, porque las reglas más finas la romperían. Añadir también
  tests para `covers: false` (en el builder y en Q3) y haz que una arista sin covers falle
  visiblemente. Añadir también una frase a @DESIGN.md "`covers` es la fuente de verdad sobre la
  cobertura de una póliza respecto de un efecto. El builder calcula esta propiedad; Q3 la consume y
  no reproduce la lógica de cobertura", en inglés, claro."
- **L3** (decision, option A): the conflict raised before writing code was that today's `covers`
  folds the ceiling in (`graph.py:628`), which makes §2.4's `VIOLATES` branch unreachable once Q3
  reads `covers` as the coverage source. The human chose scope-only: `covers` answers "does the rule
  reach this effect", the ceiling stays a violation computed in Q3 from `amount` and `max_amount`.
- **L4** (evidence, 2026-11-30, `relate` v1.3.0, observed by running `DESIGN.md` §3's Cypher verbatim
  against the committed `store/autopsy.rl`): Q1A `d2` → 1 row; Q1B `d1` → 1 row, 2 hops; Q2
  `doc-poison` → `session_count 2`, `chunk_count 1`, `influenced_decisions 2`; Q3 unfiltered → 3 rows
  (`d3` `UNSUPPORTED:no_policy`, `d1`/`d2` `covered` with `covers: true`), so the filtered set is
  `{d3}`. The graph already answers all three; this milestone writes them down, gives them one home
  and pins them.
- **L5** (evidence): `relate --help` documents `--param N=V` ("V parsed as JSON scalar, bare words
  are strings"); a JSON-quoted value (`--param decision_id='"d2"'`) binds as the string `d2`, and
  `IS NULL` / `= true` both execute. All three facts were probed against the committed store before
  the seam was written.
- **L6** (evidence, 2026-11-30, closure): `uv run pytest -q` → **158 passed** (52s), exit 0;
  `uv run pytest -q tests/test_queries.py` → 13 passed. Rebuilding the committed traces with the new
  builder into a temporary bundle answers the same counts (27 nodes, 34 edges) and the same Q1A
  (`decision_id=d2`), Q2 (`document_id=doc-poison`) and Q3 rows as `store/autopsy.rl`, so the
  committed bundle is not stale and was **not** recommitted. The two verdicts the committed data
  cannot show were answered on a temporary store built from the committed traces with three rules
  (one covering, one `currency: USD`, one `max_amount: 100`): `UNSUPPORTED:does_not_cover` and
  `VIOLATES:amount_exceeds`. Not verified: that the committed bundle is what the committed traces
  regenerate under the numeric contract (`autopsy verify`, M4) — the rebuild comparison is evidence,
  not the check; the `covers: false` and `VIOLATES` branches on the committed data, which carries
  neither case; any rendering of these rows (M4's report); and the unsanitized/abort half of
  principle V, which M1 recorded as unverified.
