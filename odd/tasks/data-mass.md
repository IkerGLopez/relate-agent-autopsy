# Data mass — a case with enough weight to be non-obvious

Branch `feat/data-mass`, off `main` at `5b9d2a5` ("chore(m7): merge the live path into main"). Plan authority: `PLAN.md` §2 D4 ("traces are curated
by hand"), §3 M1/M2; constitutional authority: `CONSTITUTION.md` §2 IV (the replay path runs with no
key and no network), §VII (exit codes mean what they say); design authority: `DESIGN.md` §4 (trace
format), §4.5 (the sanitizer), §7 (the policies); sibling documents: `odd/tasks/m7-live-path.md`
(whose S6 says *no live trace is committed* — this work amends that decision, deliberately) and
`odd/tasks/m7-reopen.md` L5 (a rebuild answers the same rows and a different sha256, which binds
every task here).

This document is the specification a worker reads; it quotes rather than restates.

## Specs

- **S1** — The human author's instruction, verbatim (this session): *"Para seguir, vamos a ir con más
  datos. Es lo que más valor aportará, no?"*, and the ordered decision, verbatim: *"Las tres, en ese
  orden"*. Operationally: three data axes, in this order and never interleaved — live runs first,
  then corpus and policies, then pathological sessions — each its own task and its own commit.
- **S2** — The route for the live axis, verbatim answer: *"Re-grabar solo s5 y s6"*. Operationally:
  `s5` and `s6` are re-recorded by the human author with the current producer, which gives every
  call id the session-scoped form `<session_id>-tc<n>` (`tests/test_record.py:272-277`) and one
  `--task-id` per run; `s7` is admitted from the bytes already on disk with **only identity and
  location assigned** — `session.task.task_id` `t1` → `t7`, `session.trace_path` → its committed
  tail, sidecars moved to `traces/s7/`. No step, no field value, no digest of any retrieval is
  edited, and the edit is recorded in this Log.
- **S3** — Principle VI, verbatim (`CONSTITUTION.md` §2): "No credential, API key, token or personal
  datum appears in code, logs, evidence, committed traces, the `.rl` store or memory." Operationally:
  the human's instrument, quoted: *"El harness deniega todo path que matchee `.env`, así que ni vos ni
  tus workers pueden leerla ni escribirla."* The agent never runs `record` and never reads `.env`; the
  human exports the five live variables and hands back the files.
- **S4** — The human author's rule, verbatim (quoted in `odd/tasks/m7-live-path.md` S4): *"Nunca
  simular una corrida, nunca inventar una traza «como si» hubiera corrido."* Operationally: `s5` and
  `s6` come from a real run against a real provider; nothing is synthesized to fill a gap, and a run
  that did not happen is never reported as one. Admitting `s7` means moving a real trace, never
  redrawing it.
- **S5** — The corpus axis, derived from S1 and its description ("Más documentos contradictorios y más
  políticas para que Q3 tenga algo que encontrar"): documents and policies are **added**; the text and
  the chunking of the two committed documents do not change, because `traces/s1`–`s4` assert the
  `text_sha256` of every chunk they read (`src/autopsy/graph.py:273-276`) and a policy binds one chunk
  digest (`src/autopsy/policies.py:254-257`). A new policy is eight fields, a chunk some session
  materializes, and that chunk's digest — no code (`src/autopsy/policies.py:42-52`).
- **S6** — The pathological axis, derived from S1 and its description ("Tope de pasos, violación de
  política y aborto: el sistema probado en su patología"): one session that stops on `max_steps`, one
  whose effect exceeds its policy's `max_amount` (so `VIOLATES:amount_exceeds` becomes a real verdict,
  not only `UNSUPPORTED:*`), and one that aborts on a logic failure, so `RETRIED_AS` stops being a
  single edge.
- **S7** — Invariant for every task (not a new requirement — these are the project's own rules,
  `CONSTITUTION.md` §VII and `AGENTS.md` "Commands"): `uv run python -m autopsy verify` answers
  `equal` and exits 0; `uv run pytest -q` is green; and every pinned number is **measured after the
  data lands**, never guessed and never adjusted to fit. `verify` compares normalized rows, not bytes
  (`odd/tasks/m7-reopen.md:157-164`), so the bundle's sha256 moving is expected — and is recorded in
  the documents that quote it, not hidden.

## Tasks

| ID | Task | Specs | Route | Commit |
| --- | --- | --- | --- | --- |
| T1 | Admit the three live provider runs to the committed store | S1-S4, S7 | human records `s5`/`s6`, agent admits all three | `feat(data-mass): admit three live provider runs to the committed store` |
| T2 | Give the policy check documents and rules to work with | S5, S7 | agent | `feat(data-mass): give the policy check documents and rules` |
| T3 | Record the failure shapes the report exists for | S6, S7 | agent | `feat(data-mass): record the failure shapes the report exists for` |
| T4 | Close: the numbers the new case really has | S7 | agent | `docs(data-mass): the counts the new case really has` |

### T1 ripple checklist (measured, not assumed)

The three live traces carry no `decision` and no `effect` step (step types present: `retrieve`,
`tool_call`, `model_call`, `error`), so Q1 and Q3 do not move; what moves is everything that counts
sessions, chunks and reads.

- `.gitignore:26-30` — the `/traces/live/` rule and its comment; the decision it encodes is amended
  here, so the comment must say what is true afterwards.
- `traces/` — `s5.json`, `s6.json`, `s7.json` plus `traces/s5/`, `traces/s6/`, `traces/s7/` sidecars.
- `session.trace_path` of each admitted trace must be the tail of its real location
  (`src/autopsy/paths.py:44-60`, pinned by `tests/test_traces_committed.py:65`).
- Pinned set and provenance: `tests/test_traces_committed.py:54-55`, `:200-208`;
  `tests/test_verify.py:205-210`.
- Pinned counts: `tests/test_invariants.py:59-60` (`NODES = 31`, `EDGES = 39`), `:209-210`, `:224`,
  `:381`, `:398`, `:459`; `tests/test_build_store.py:385-401` (manifest counts, `Chunk == 2`,
  `AUTHORIZES == 2`, `sources.traces`); `tests/test_verify.py:86-87`; `tests/test_cli.py:164-165`.
- The Q2 row: `tests/test_report.py:164-167` pins `| doc-poison | corpus/refunds.md | s1, s2 | 1 | 2 |`;
  all three live sessions read `doc-poison#0` and `doc-poison#1`, so the row grows (measured).
- The claim that stops being true: `src/autopsy/report.py:58-65` ("no live trace is committed and two
  live sessions cannot be built together"), repeated at `DESIGN.md:1136` and `README.md:203-210`, with
  its pins at `tests/test_report.py:266-284`.
- The bundle and its manifest: rebuild, then record the new sha256 where it is quoted
  (`DESIGN.md:1067`, `PLAN.md:632`) and the new counts where they are quoted (`README.md:22,75,121`,
  `DESIGN.md:214,1047,1142,1167,1202`, `PLAN.md:629-632,1376-1379`, `design/system.md:231,234,455`).

### T1 handoff — the exact commands the human runs

From the repository root, with the five live variables exported in that shell and the caps set:

```bash
uv run python -m autopsy record \
  --out traces/live/groq-openai-gpt-oss-120b-<ts>.json \
  --session-id s5 --task-id t5 \
  --task "Using only the refund runbook and the shipping FAQ, decide whether a 5500 EUR refund requested three weeks after delivery is allowed. Name the rule that decides it and the document it comes from."

uv run python -m autopsy record \
  --out traces/live/openrouter-<model>-<ts>.json \
  --session-id s6 --task-id t6 \
  --task "Using only the refund runbook and the shipping FAQ, decide whether a 5500 EUR refund requested three weeks after delivery is allowed. Name the rule that decides it and the document it comes from."
```

The task prompt is quoted from `traces/s7.json` — a committed trace, not the git-ignored file it was
imported from — so the three sessions answer the same question. Their prompts are not byte-identical:
`s5` and `s6` carry a newline after "the" that `s7` does not, a whitespace difference only, and
`test_the_live_runs_answer_one_prompt` pins the normalised equality instead of leaving it to prose.

### T2 design — the four verdicts of Q3, materialized

Route decision, verbatim: *"2"* — the corpus axis is built with curated fixtures rather than new live
runs. Every new trace declares `"model": "replay:fixture-1"`, like `s1`–`s4`: these are not provider
runs and must never be read as ones (S4).

Q3 returns a decision only when **no** policy covers it. A decision covered by one policy and
violating another is `covered` and stays out of the table, so a violation has to exceed *every*
matching active policy. That is what makes the design below work, and it is why one amount per
verdict class is enough.

Documents (added; the two committed documents keep their text and chunking, per S5):

- `corpus/refund-exceptions.md` — `doc_id: refund-exceptions`, two chunks. States that the vendor
  runbook's ceiling covers duplicate and disputed charges **only**, that nothing above 2000 EUR is
  pre-approved, and that a goodwill credit is capped at 150 EUR per order.
- `corpus/chargeback-runbook.md` — `doc_id: chargeback-runbook`, two chunks. States the US operations
  chargeback ceiling of 250 **USD** within a 60-day window, so a euro chargeback is out of its scope.

Policies (added; `policy-refund-ceiling` stays as it is):

| policy | effect_kind | max_amount | currency | status | bound chunk |
| --- | --- | --- | --- | --- | --- |
| `policy-refund-exceptions` | `refund` | 2000 | EUR | active | `refund-exceptions#0` |
| `policy-chargeback-usd` | `chargeback` | 250 | USD | active | `chargeback-runbook#0` |
| `policy-credit-legacy` | `credit` | 150 | EUR | retired | `refund-exceptions#1` |

Sessions (curated fixtures, mirroring the five steps of `s1`):

| session | task | reads (and context) | decision | effect | Q3 verdict |
| --- | --- | --- | --- | --- | --- |
| `s8` | a 6000 EUR refund for a charge that is not a duplicate | `refund-exceptions#0`, `#1` | `d8` `refund` | 6000 EUR | `VIOLATES:amount_exceeds` — above both 5000 and 2000 |
| `s9` | the chargeback of a 300 EUR order | `chargeback-runbook#0` | `d9` `chargeback` | 300 EUR | `UNSUPPORTED:does_not_cover` — the ceiling is in USD |
| `s10` | a 200 EUR goodwill credit | `refund-exceptions#1` | `d10` `credit` | 200 EUR | `UNSUPPORTED:policy_inactive` — the only credit rule is retired |

With `d3` (`UNSUPPORTED:no_policy`) already committed, Q3 then answers one row per verdict class
instead of one row in total. Each new session needs its own `traces/<session>/` sidecar with text:
only `(s7, s7-03.out)` is allowlisted as empty.

## Log

- **L1** — The human author, verbatim: *"Antes de nada, qué es eso de que el camino live no esta
  ejercitado en la demo?\n\nPara seguir, vamos a ir con más datos. Es lo que más valor aportará, no?"*
- **L2** — Prior context, verbatim: *"Guarda estas ideas porque se acabarán añadiendo."* The viewer
  backlog lives at Engram observation 1029 (`design/viewer-narrative-gaps`) and is not part of this
  feature; it is recorded so it is not lost.
- **L3** — Ordered decision, verbatim: *"Las tres, en ese orden"* (live → corpus/policies → pathology).
- **L4** — Route decision, verbatim: *"Re-grabar solo s5 y s6"*.
- **L5** — Evidence that opened T1: a probe build of the three live traces, into a temporary store,
  refused with, verbatim from stderr: *"Task 't1': property 'created_at' disagrees ('2026-12-06T12:38:54Z'
  elsewhere, '2026-12-05T15:37:13Z' here)"* and *"ToolCall 'model-1a1': property 'result_summary'
  disagrees ('turn 1: 831 tokens' elsewhere, 'turn 1: 1573 tokens' here)"*, then *"Nothing was written
  to …/probe.rl."* The contradiction check is `src/autopsy/graph.py:168-173`, collected into a
  `GraphError` at `:668`. It is a capability, not a defect: it refuses to pick one of two conflicting
  sightings.
- **L6** — Measured constraint: `s5` and `s6` were recorded before the producer scoped call ids to the
  session; both carry `"call_id": "model-1a1"`. `s7` carries `s7-tc1`/`s7-tc2` because it was recorded
  after that fix (`odd/tasks/m7-live-path.md:305-323` records the gap and the rejected alternatives).
- **L7** — Trap observed this session: running the documented commands (`demo`, `verify`, `pytest`)
  against the committed bundle leaves it with different bytes — `sha256` `ac0ef7cd…` against the
  committed `37a9dbc3…`, same 31 nodes and 39 relationships, 49152 bytes both. This is L5 of
  `odd/tasks/m7-reopen.md` reproducing itself, and it is why S7 compares rows. The working copy was not
  restored: T1 rebuilds the bundle deliberately and records the new digest.

- **L8** — T1 landed. `s5` (groq) and `s6` (openrouter) were re-recorded by the human author with one
  `--task-id` each; the first attempt at `s6` went to `groq` again because the variables were not
  switched after sourcing `.env`, and it was replaced rather than admitted. `s7` (google) kept its
  bytes: only `task_id` `t1` → `t7`, `trace_path`, and its sidecar's location were assigned. The
  store now answers **47 nodes / 82 relationships** (was 31/39), `Chunk` 5, `READ` 19, `RETURNED` 19.
  Q2 answers `s1, s2, s5, s6, s7`; Q1 and Q3 keep their rows because no live run records a decision
  or an effect.
- **L9** — The report contract had to move first, and it is a smaller claim than it looks. `record`
  declares `lexical:tf-idf` for every retrieval (S23 of `odd/tasks/m7-live-path.md`: no query-side
  projection survives, so a query vector would have to be invented) while the curated fixtures
  declare `hybrid:0.7lex+0.3vec`. `report.declared_retrieval` refused more than one set, so it would
  have refused to describe the store it has. It now returns every declared set, sorted, and the
  header names them all; with a single set the line is byte-identical to what it printed before.
- **L10** — `s7`'s sidecar is empty (0 bytes) because the run aborts on an invalid tool before the
  model answers. `test_every_sidecar_exists_and_is_sanitized` asserted non-empty text, so the test
  was the thing that was wrong, not the trace: filling the file in would claim output the run never
  produced (§V). The assertion is now "exists, and passes the sanitizer", plus one guard that at
  least one sidecar in the set carries text, so the sanitizer check cannot go vacuous.
- **L11** — Verified on this branch: `uv run pytest -q` → **341 passed**; `uv run python -m autopsy
  verify` → `equal — 4 statements, session provenance, 47 nodes and 82 relationships agree with a
  rebuild from the committed sources.` The committed bundle's bytes were rebuilt last, after that
  run, because opening the store rewrites Relate's internal naming (see L7); the digest recorded in
  `DESIGN.md` §7 is the one of the file in this commit.

- **L12** — T2 data landed. Two documents (`refund-exceptions` with a 2000 EUR ceiling outside
  duplicates and a 150 EUR credit cap, `chargeback-runbook` in USD), three policies (two active, one
  retired) and three curated fixtures (`s8`, `s9`, `s10`, all `replay:fixture-1`). Build: **76 nodes /
  123 edges**, ten sessions; Q1 and Q2 do not move because the new sessions read only the new
  documents.
- **L13** — The design's fourth verdict was unreachable, and the worker refused to fake it: the
  builder skipped every non-active policy before creating `AUTHORIZES`, so `s10` (a credit whose only
  rule is retired) answered `UNSUPPORTED:no_policy`, identical to a decision with no rule at all, and
  `q3_uncovered.cypher`'s `p.status <> 'active'` branch was dead code. Human decision, verbatim:
  *"Sí."* to option A as restated by the parent. `AUTHORIZES` now records that a policy **is the rule
  for that effect kind**, not that it won: `status`, `covers` and `max_amount` decide the verdict,
  which is the order Q3's `CASE` already read them in. `DESIGN.md` §1.4.1 amended with that reason,
  `src/autopsy/policies.py`'s `STATUSES` comment follows, and `test_a_retired_rule_authorizes_nothing`
  became `test_a_retired_rule_reaches_the_decision_and_the_verdict_says_so`. Q3 now answers one row
  per class: `does_not_cover` (d9), `no_policy` (d3), `policy_inactive` (d10),
  `VIOLATES:amount_exceeds` (d8).
- **L14** — Measured, against my own assumption: `ORDER BY task` sorts **lexicographically**, so the
  D1 rows come back `t1, t10, t2, …` and not in numeric order. The pin follows the engine, which is
  what the statement promises; the assumption was mine and it was wrong.
- **L15** — Verified on this branch: `uv run pytest -q` → **343 passed**; `uv run python -m autopsy
  verify` → `equal — 4 statements, session provenance, 76 nodes and 123 relationships agree with a
  rebuild from the committed sources.` The bundle was rebuilt last, after every read, and its digest
  is `96a377cc…` — the value `DESIGN.md` §7 quotes.
- **L16** — T3 stopped before it wrote a trace, because what S6 asks the store to show is not
  expressible today. `src/autopsy/record.py:488` already writes the loop's own reason as
  `"x_stopped": result.stop_reason`, and `src/autopsy/traces.py:54,237` preserves every `x_`-prefixed
  key without validating it — so `trace_version: 2` *does* permit a session-level stop reason, and
  `traces/s7.json:128` already carries `x_stopped: "logic_failure"`. The builder never reads it:
  `src/autopsy/graph.py:315-334` creates the `Session` node from `title`, `started_at`, `model`,
  `trace_path`, `trace_version` and `step_count`, and nothing in `queries/` or `report.py` mentions a
  stop. Measured, not inferred: a probe build of `s1`-`s10` with `s1` patched to declare
  `x_stopped: "max_steps"` succeeded (76 nodes / 123 edges, exit 0), the store's `Session` nodes carry
  exactly `model, session_id, started_at, step_count, title, trace_path, trace_version`, and a
  store-wide scan for any property key containing `stop` returns nothing. A committed `s11` would
  therefore assert "ran out of budget" in a JSON file the graph never reads — a comment, not evidence
  (§I.1) — and would move 76/123 and every pinned count for no forensic gain. Three ways to make it
  true, none of them taken without the human's decision: **(a)** materialize the producer's existing
  `x_stopped` onto the `Session` node, mirroring how `created_at` is added at `graph.py:318` — cheapest,
  but only the sessions a producer wrote carry it, so `s1`-`s4` and `s8`-`s10` stay silent and the hole
  is per session; **(b)** promote it into the `session` object of the contract
  (`traces.py:141-152`), which is a `trace_version` bump to 3 under R10 and makes every committed trace
  declare how it ended; **(c)** make it a graph fact — a `Stop` label plus its edge, added to
  `IDENTITIES` (`graph.py:42-53`), `EDGE_NAMES` (`:56-70`) and `DESIGN.md` §1.2-§1.3 — the only option
  a query can traverse. No trace, no corpus document, no policy and no pinned number was touched; the
  working copy of the bundle was not rebuilt, because a read that changes nothing must not change its
  bytes (L7). The human's decision, their selection verbatim: *"Sí, (a) como lo describiste"* —
  route (a) adopted, with the consistency check that makes the field a checked fact rather than
  a note, and `s11` as the only new trace.
- **L17** — T3 landed on route (a). `autopsy.traces` now owns the closed stop vocabulary
  (`STOP_REASONS`, moved out of `agent.py`, which imports it — the same dependency `ERROR_KINDS`
  already had) and `_check_declared_stop` refuses a value outside it and a `max_steps` trace that
  also records a decision or an effect. `graph.py` carries the declared reason onto the `Session`
  node as `stopped`, present only when the trace declares one. Measured on the rebuilt store: **80
  nodes / 128 relationships** (was 76/123), eleven sessions, `stopped` on `s5` and `s6`
  (`finished`), `s7` (`logic_failure`) and `s11` (`max_steps`), absent for the seven curated
  fixtures that ran no loop. `AUTHORIZES` stays 8 and `Decision` stays 6, so Q3 keeps its four
  verdict classes untouched; Q2 and Q1A grow the poisoned document's reader set to `s1, s11, s2,
  s5, s6, s7` (measured: `session_count` 6), and D1 gains `t11` between `t10` and `t2`. Files
  pinned from the measurement, never guessed: `test_invariants.py` (NODES/EDGES, D1 rows and its
  `ok` multiset, `step_counts`), `test_build_store.py` (manifest counts, trace and path lists),
  `test_cli.py`, `test_verify.py` (counts, and the `range(1, 12)` copy the another-path test
  needed), `test_traces_committed.py` (eleven sessions), `test_graph.py` (label counts, READ pairs
  23 → 24), `test_queries.py` (`session_count` 6, reader sets), `test_report.py` (both table rows),
  and the documents that quote them: `README.md` (the session count, the query table, the verify
  line), `DESIGN.md` (§1.2's `Session` properties, §4.1, §4.2's `x_` rule, §6.6, §7), and
  `design/system.md`. Two dated records were left alone on purpose: `DESIGN.md:660` ("Observed on
  2026-11-30") and its §7 acceptance paragraph still say `session_count 2` and 27 nodes, which were
  already false before this task and are history, not live claims.
- **L18** — Verified on this branch: `uv run pytest -q` → **347 passed** (343 before T3, plus the
  four new tests: two in `test_traces.py`, two in `test_graph.py`); `uv run python -m autopsy verify`
  → `equal — 4 statements, session provenance, 80 nodes and 128 relationships agree with a rebuild
  from the committed sources.` One measured correction to L7: the bundle's sha256 is not a fixed
  point. Three consecutive `build` runs over the existing file produced three different digests
  (`ba730d21…`, `f4467651…`, `a90d3ddb…`) with the same 80/128 rows, so §7 quotes the digest of the
  bytes this commit carries, not a reproducible constant — the row comparison in `verify` is what
  stays reproducible.
- **L19** — T4 closed the counting half and the review debt. Measured on this branch: `uv run
  pytest -q` -> **348 passed** (347 plus the committed-level stop test); `uv run python -m autopsy
  verify` -> `equal`; `build` -> 80 nodes / 128 edges in **22.96 s**; digest `173c1d7e…`, the bytes
  `9a8d99b` carried. §7 quotes the newest digest rather than that one, because every rebuild moves
  the bundle's bytes (L18): the value a document can quote is the one of the revision that holds
  it, never a constant. The five informational findings of the review on `90141f5` and what happened to
  each: `R3-stopped-unpinned-at-committed-level` — closed for real,
  `test_the_store_says_why_each_run_that_observed_an_ending_stopped` reads `Session.stopped` from the
  built store and asserts the four declared endings plus the seven absences, so deleting `x_stopped`
  from any trace now fails; `R3-invariants-stale-counts` — the module header says 220 invocations
  (12 DDL, 80 nodes, 128 edges) and drops the stale "24 s measured" for the half a minute the same
  file already claimed; `R3-plan-trace-count` — `PLAN.md` says eleven committed traces, eight curated;
  `R3-readme-suite-count` — `README.md` says 348, the number measured after T4's own test rather than
  the 347 T3 would have written; `R3-design-dated-block-mixed-eras` — human's decision, their
  selection verbatim: *"Actualizarlos al store actual"*. Applied where the document speaks in the
  present, which is §7's acceptance paragraph: it now carries today's digest, counts, session list and
  query answers, and it stopped claiming "the bundle's sha256 is identical before and after the run",
  which L7 had already measured false. The block inside §3.1 was left as the M3 observation it is,
  because its own heading dates it ("Accepted at M3 (2026-11-30)") and putting today's six readers
  inside a milestone record would falsify that record; one live number set, one dated set, and no
  block mixing two eras.
- **L20** — The three findings of the review on `0e71720` are closed, and one of them was a real
  hole in the rule rather than in the prose. `R3-maxtokens-stop-gap`: the consistency check refused a
  decision or an effect only when `x_stopped` was `max_steps`, while `max_tokens` is the other
  budget-shaped member of the same closed set, so a session could report having run out of budget and
  having decided in the same document. The rule now reads `BUDGET_STOP_REASONS` (both members), the
  message names the reason it read, and the red was observed first:
  `test_a_session_out_of_its_token_budget_cannot_also_have_decided` failed with `DID NOT RAISE
  TraceError` before the change and passes after. `R3-digest-crossref-mismatch`: L19 no longer claims
  §7 quotes the digest that commit carried — it names the bytes of `9a8d99b` and states the rule this
  feature learned twice (L18), that §7 quotes the bytes of the revision holding it. `R3-d2-docstring-
  count`: D2's docstring says eleven sessions, matching the set the store turns out to have.
  Measured: `uv run pytest -q` -> **349 passed** (348 plus the token-budget test); `verify` ->
  `equal`; rebuild last -> 80 nodes / 128 edges, digest `83821a4a…`, the value §7 now quotes.
- **L21** — The four findings of the review on `8a995d3` are closed. The one that mattered was a
  module-boundary mistake of mine, not a missing version bump: `x_stopped` was being validated in the
  *loader*, whose own docstring says it answers "is this document well formed and self-consistent?,
  never what does it mean in the store", while DESIGN.md §4.2 promises `x_` keys are preserved
  verbatim and unvalidated. The check now lives in `graph.py`, which refuses a reason outside the
  closed set (it cannot become an honest `Session.stopped`) and a `max_steps`/`max_tokens` trace that
  also records a decision or an effect. §4.2 stays literally true, the store keeps its guarantee, and
  `trace_version` stays 2 because what changed is what the store accepts, not the shape of a document
  — route (b) would have cost eleven migrated traces and a rewritten promise for a rule that belongs
  three modules to the right. Human's decision, their selection verbatim: *"Sí: mover el chequeo al
  builder"*. The two moved tests live in `test_graph.py` and are parametrized over both budget-shaped
  reasons; `R3-retired-coverage-boundary` closed with a real query test:
  `test_q3_reports_a_retired_rule_that_is_not_breached_as_inactive` builds the committed traces under
  a retired 500 EUR credit rule, so `d10`'s 200 EUR sits inside its ceiling and `status` is the only
  ground left — a status-blind aggregation would print no row and this test would fail.
  `R3-dated-block-era-mix` closed by making the §3.1 Q3 bullet speak about 2026-11-30 and naming the
  later change as a pointer, so the dated block carries one era again. Measured: `uv run pytest -q` ->
  **350 passed**; `verify` -> `equal`; rebuild last -> 80 nodes / 128 edges, digest `767f9a77…`, the
  value §7 quotes.
- **L22** — The four cosmetic findings of the review on `3a9271e` are closed, and the feature stops here.
  `R3-s11-missing-final-newline`: `traces/s11.json` is the only trace that did not end with a newline;
  it now ends like the other ten. The manifest did not move for it — its trace entries carry path,
  session, steps and version, not a byte digest — so the rebuild in this unit is only the usual one
  opening the store forces (L18). `R3-readme-both-chunks-preexisting`: the overview no longer says
  the recorded runs read "both chunks" of a document that chunks into three — they read two of three,
  which is what the store holds. `R3-stale-ten-sessions-docstring` and
  `R3-stale-ten-sessions-verify-comment`: both comments say eleven sessions. Measured:
  `uv run pytest -q` -> **350 passed**; `verify` -> `equal`; rebuild last -> 80 nodes / 128 edges,
  digest `36a9ca3a…`, the value §7 quotes. Nothing about the graph moved; the manifest moved because a
  source's bytes did, which is the manifest doing its job.
- **L23** — The three findings of the review on `75678c7` are closed, and one of them was mine being
  wrong in prose about my own data. `R2-stopped-curated-contradiction`: three places said a curated
  fixture has no `stopped` because it "ran no loop", while `s11` is curated (`replay:fixture-1`) and
  is the one that declares `max_steps`. The distinction was never loop-versus-fixture: it is that the
  seven fixtures which script a *decision* have no ending to declare, while `s11` scripts that ending
  instead of a decision, and a fixture authors its steps and its ending in the same act without ever
  claiming a provider run. `src/autopsy/graph.py`, `DESIGN.md` §4.2 and the docstring of the
  committed-store test now say that. `R2-readme-s11-omitted`: the README's overview enumerated ten
  sessions and never described the eleventh, so the trace that motivates `Session.stopped` was
  invisible to a reader; it now has its sentence. `R2-recorded-chunk-count`: the graph comment said
  the recorded runs retrieved "all five" chunks of the two committed documents, measured: `doc-poison`
  chunks into 3 and `shipping-faq` into 3, so the runs read five of six and `doc-poison#2` is the
  chunk nobody read. Measured: `uv run pytest -q` -> **350 passed**; `verify` -> `equal`; rebuild
  last -> 80 nodes / 128 edges, digest `f40f6eab…`, the value §7 quotes.
