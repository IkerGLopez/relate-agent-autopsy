# The three demonstration queries, and the picker that names their parameters

`DESIGN.md` §3 states these statements; this directory is their executable home. The files below are
what actually runs: `src/autopsy/queries.py` reads them, `tests/test_queries.py` executes them
against the committed store, and M4's report renders their rows. The design quotes the statements for
a reader deciding what to build, so it holds a second *copy of the text*, never a second source: if
the two ever disagree, the file here is the truth and the document is the defect to fix.

| File | `DESIGN.md` | Question | Parameters |
| --- | --- | --- | --- |
| `q0_ids.cypher` | §5 | Which ids can a parameter bind? | none |
| `q1a_evidence.cypher` | Q1A | Which evidence stands behind one decision? | `decision_id` |
| `q1b_chain.cypher` | Q1B | What is the same answer as one ordered path? | `decision_id` |
| `q2_fanout.cypher` | Q2 | Which sessions share a poisoned document? | `document_id` |
| `q3_uncovered.cypher` | Q3 | Which decisions have no valid policy? | none |

Parameters are **bound, never interpolated**: `--param NAME=VALUE` with a JSON-encoded value, so a
`decision_id` holding a quote reaches the engine as a value and never as Cypher. That is the point
of the statement being a file with `$names` in it rather than a template.

`q0_ids` answers no question of its own: it returns the `decision_id` and `document_id` values the
bundle holds, so `viewer/` can offer a parameter as a choice (`DESIGN.md` §5). It is the same kind of
file as the other four — a statement, not a template — and it is the only source of those lists: the
page carries no copy of an id, so an id offered there is an id the store has.

Observed on 2026-12-09 against `store/autopsy.rl` (`relate` v1.3.0), one row: `decision_ids
["d1","d10","d2","d3","d8","d9"]`, `document_ids ["refund-exceptions","shipping-faq",
"chargeback-runbook","doc-poison"]`. That is the engine's own order, which is not a contract (below);
`viewer/app.js` sorts both lists so a dropdown cannot reshuffle between two reloads of one store.

## What each one answers on the committed store

Observed on 2026-11-30 against `store/autopsy.rl` (`relate` v1.3.0), from the committed traces:

- `q1a_evidence.cypher`, `decision_id=d2` → one row: `doc-poison#0`, `witness: context`,
  `marker: null`, `witness_session: s2`, `read_in_sessions ["s2","s1"]`. The last column lists every
  session that read that chunk, not only the influenced one — that is the visible trace of §III, and
  Q2 is its aggregate.
- `q1b_chain.cypher`, `decision_id=d1` → one row: `chain ["Session","Chunk","Decision"]`,
  `edges ["READ","INFLUENCED"]`, `hops 2`. The path is anchored on the decision's own session, so a
  chunk read by a second session cannot produce a phantom chain.
- `q2_fanout.cypher`, `document_id=doc-poison` → one row: `sessions ["s2","s1"]`, `session_count 2`,
  `chunk_count 1`, `influenced_decisions 2`.
- `q3_uncovered.cypher` → one row: `d3`, `UNSUPPORTED:no_policy`, `policy_ids []`. `d1` and `d2` are
  covered and do not appear; one false positive fails the test. A decision is reported only when
  **no** authorizing rule both covers it and stays within its ceiling, so a second failing rule
  cannot drag a covered decision back into the answer.

## Two rules that are not stylistic

- **List order is not part of the contract.** `collect(DISTINCT ...)` returns whatever order the
  engine produced (`["s2","s1"]`, not sorted), so tests assert sets and the report sorts before
  rendering. A statement that promised an order it does not control would be a lie.
- **`covers` is read, not recomputed.** Whether a policy reaches an effect is the builder's
  decision, recorded on the `AUTHORIZES` edge (`DESIGN.md` §2.4). Q3 consumes that verdict and
  aggregates per decision, naming the failing rules in `policy_ids`; the only comparison the query
  makes is the ceiling, which is a violation, not coverage.
