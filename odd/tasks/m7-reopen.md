# M7 reopen — the abort half of principle V

Branch `feat/m7-v-abort`, off `main` at `78b9696`. Plan authority: `PLAN.md` §3 M7, §5 row V, §3.1;
constitutional authority: `CONSTITUTION.md` §2 V and §4 (Evidence); design authority: `DESIGN.md`
§4.1–§4.4 — §4.4 already specifies the behaviour, so no format change is in scope and R10 does not
apply. This document is the specification a worker reads; it quotes rather than restates.

The human author's instruction, verbatim: *"Hay que reabrir todo."* Asked which shape the abort
evidence should take, they answered *"Qué recomiendas?"*, so the shape below is the agent's
recommendation and the shape of record unless the human author says otherwise.

## Specs

- **S1** — Principle V, verbatim (`CONSTITUTION.md` §2): "Transient failures — network, rate limits,
  provider timeouts — may be retried with backoff, and **each attempt is a visible node**: the failed
  call, its error, and the retry. Logic failures (invalid tool, malformed step, impossible state) are
  recorded and abort rather than being retried into agreement. Partial results are never filled in to
  look complete." Operationally: one curated session records a logic failure, and the committed store
  shows it as that session's terminal step. A store that merely *could* record one is not evidence.
- **S2** — The gap being closed, verbatim (`PLAN.md` §5 row V): "The logic-failure-aborts half is
  **not** demonstrated and stays unverified: a `step_type` violation aborts the session per
  `DESIGN.md` §4.4, and no curated session carries that abort." That sentence is the claim this work
  retires; it is replaced only when a committed trace carries the abort and the store shows it.
- **S3** — The representation, verbatim (`DESIGN.md` §4.4): "**Logic failures are not retried** (§V). A
  `step_type` violation, an unknown tool, or an impossible state aborts the session; the trace records
  the abort and the build records it as the session's terminal step. The demo exercises only the retry
  half, and `README.md` must say so." The last clause is the *current* state and moves with this work:
  after it, the demo exercises both halves and both documents say so.
- **S4** — The shape, recommended and taken as the shape of record: **a new session `s4` that aborts**,
  not an extension of `s3`. Reason: `s3` already commits a decision (`waive_late_fee`); a session that
  decides and also aborts mixes two histories a reader has to untangle, and principle V is about what
  happens when a session *cannot* finish. Consequence to state everywhere it is now claimed: the demo
  has **four** traces and the report says what `s4` did — it aborted — without pretending it decided
  anything.
- **S5** — No format drift. `trace_version` stays `2`; `traces/s1.json`, `s2.json` and `s3.json` stay
  byte-identical; `src/autopsy/traces.py`'s unknown-field strictness and the sanitizer are unchanged
  and still enforced on read. If the existing contract cannot express the abort, **stop and report the
  conflict** — do not widen the schema to fit a new fixture, which is exactly R10.
- **S6** — Evidence, verbatim (`CONSTITUTION.md` §4): "Record what was checked, on which candidate and
  environment, and what remains unverified." Operationally: every number this change moves is
  re-observed and quoted — node and edge counts, the bundle's sha256, the suite's total — and a
  historical statement that quotes an old count **stays as history**, labelled by its commit, instead
  of being rewritten to the new number.
- **S7** — What must not move: `queries/*.cypher` and the rows they answer (Q1A/Q1B at `decision_id=d1`,
  Q2 at `document_id=doc-poison`, Q3 exactly `{d3}`). An aborted session has no decision, so it must not
  appear in Q3's answer; if it does, the query or the trace is wrong, not the expectation.
- **S8** — Secrets and personal data, verbatim (`CONSTITUTION.md` §2 VI): "No credential, API key,
  token or personal datum appears in code, logs, evidence, committed traces, the `.rl` store or
  memory." The new trace is sanitized like the others and carries no real provider output.
- **S9** — The freeze and the video. The store changes here, so **the video (OW14) must not be recorded
  before this work lands and its bundle is final**. Freeze stays Thu 10 Dec 18:00 CET; anything not
  closed by then is declared, never stretched.
- **S10** — Delivery, verbatim (`AGENTS.md` "Branches and commits"): "No push, no pull request, no
  merge". Commits land on `feat/m7-v-abort` and stop there.

## Amendment (2026-12-03) — the format extension, authorised

Human author's decision, verbatim: *"Extender el formato y corregir el diseño (recomendado)"*, choosing
this option: "Tres causas nuevas al conjunto cerrado (invalid_tool, malformed_step, impossible_state),
DESIGN §4.4 corregido para no prometer un orden inexistente, traza s4 y tests. El store muestra la
verdad. Medio día. El store cambia, así que el video va después."

These five rules replace nothing above and constrain the work that S1–S10 describe:

- **S11** — The store must tell the truth about `s4`: a failed call whose reason is a **logic** failure,
  distinguishable from the four transient kinds, and the absence of any `Decision` or `Effect` for that
  session. Relabelling a logic failure as `provider_error`, `timeout`, `rate_limit` or `network` is
  forbidden by §1 and principle II and is not a route, whatever it would make load.
- **S12** — The transient/logic distinction stays visible and unchanged in its existing meaning: a
  transient failure is retryable with backoff and each attempt is a node (`s3`); a logic failure is
  never retried and ends the session (`s4`). The mechanism that carries the logic reason is the
  worker's choice **only** among ones that keep that distinction explicit in the trace or the store;
  the choice and its tradeoff are reported, not assumed.
- **S13** — `DESIGN.md` §4.4 is corrected wherever it claims more than the store can prove. Measured
  today: `ToolCall` carries no `at_step` (only `Retrieval` and `Decision` do), so "the session's
  terminal step" is a trace fact, not a store fact, unless the worker also adds the property. Either
  the sentence is narrowed to what the store shows, or `at_step` is added and the design says so. No
  sentence may keep an ordering the store does not carry.
- **S14** — `trace_version` stays `2` **unless** the change adds or renames a field, in which case the
  version bumps and `s1`–`s3` are either migrated with it or the change is refused. The worker reports
  which of the two applies and does not choose it silently; a value-set widening inside an existing
  field is not a field change, and if the mechanism chosen does add a field, that fact outranks this
  note.
- **S15** — `DESIGN.md` is CRLF on disk and the repository checks it that way; every edit ends with the
  file renormalized and `s.count("\n") == s.count("\r\n")` observed, or the diff is unusable.

Revised routing: T1 and T2 widen to the surface this amendment needs — `traces/`, `tests/`,
`src/autopsy/` and `DESIGN.md` — and stay one unit with one rationale. T3 (rebuild and re-observe) and
T4 (current-state claims, now including `src/autopsy/report.py:59` and its pin in
`tests/test_report.py`) stay the parent's and run after the worker reports.


## Tasks

| ID | Task | Specs | Route | Commit |
| --- | --- | --- | --- | --- |
| T1 | Author `traces/s4.json` (and a sidecar only if a field needs it) recording one logic failure that aborts the session, modelled on `s3.json` and validated by `load_trace`. Stop and report if the contract cannot express it. | S1, S3, S5, S8 | worker | `test(traces): record a session that aborts on a logic failure` |
| T2 | Pin the representation in the store with tests: the abort is the session's terminal step, no `Decision` and no `Effect` exist for `s4`, and Q3's answer is unchanged. | S1, S7 | worker | same commit |
| T3 | Rebuild the committed bundle and its manifest with `uv run python -m autopsy build`, and re-observe counts, sha256 and the suite. | S6 | parent | `feat(store): rebuild the bundle with the aborting session` |
| T4 | Update every *current-state* claim that the counts move — `README.md`'s quoted `verify` line and session story, `PLAN.md` §3 M7 progress and §5 row V, `DESIGN.md`'s sample of the report — leaving historical entries and "accepted at Mn" blocks untouched. | S2, S3, S6 | parent | `docs(m7): record the abort half of principle V as demonstrated` |

T1 and T2 are one unit of behaviour with the same rationale and ship together. T3 depends on them; T4
depends on T3. Nothing here touches `viewer/`, `queries/` or `policies/`.

## Log

- **L1 (2026-12-03)** — Human author's instruction, verbatim: *"Hay que reabrir todo."*, after being
  shown the three declared gaps (principle V's abort half, the Q1B panel, the live path) and told the
  freeze leaves seven days. Asked which shape the abort evidence should take, the answer was
  *"Qué recomiendas?"*: the recommendation is S4, and the three fronts keep the order stated to the
  human — V first, Q1B second, the live path last and only with a key the human author holds.
- **L2 (2026-12-03)** — Why the shape is `s4` and not an extension of `s3`, measured before writing:
  `s3` already reaches a decision (`waive_late_fee`, `d3`, which Q3 answers), and `DESIGN.md` §4.4
  describes the abort as the session's *terminal* step. A session cannot both conclude and abort, so
  extending `s3` would either weaken Q3's answer or require a second task inside a session whose
  history becomes unreadable. `s4` costs one trace and one honest sentence in the report: it aborted.
- **L3 (2026-12-03)** — The ripple, grepped rather than assumed: the bundle's counts are quoted in
  `README.md:117`, in `DESIGN.md:1167` (the sample of what `demo` prints) and in `tests/test_cli.py:164`,
  `tests/test_verify.py:86-87`, and asserted as a store invariant in `tests/test_invariants.py`. The
  many other occurrences in `PLAN.md` are §8 log entries and "accepted at M2/M3" blocks, which are
  historical by commit and are **not** rewritten by T4.

- **L4 (2026-12-03)** — **The spec's premise was wrong, and the worker measured it instead of obeying
  it.** L1/L2 assumed `DESIGN.md` §4.4 already let `trace_version` 2 record a logic failure. It does
  not: the rule is stated, the format cannot carry it. Measured on a scratch copy of `traces/` with a
  loader matrix and five builds into `/tmp`:
  - `error_kind: "invalid_tool"` → rejected, `traces.py:41` keeps `ERROR_KINDS` to the four transient
    kinds (`network`, `provider_error`, `rate_limit`, `timeout`).
  - `status: "aborted"` → rejected, `traces.py:391` closes status to `ok`/`error`, and `error`
    *requires* one of those four kinds.
  - the only loadable shapes say `provider_error` — a **transient** failure — about an unknown tool,
    which is the tidy fiction §1 and principle II forbid.
  - the session's terminal error step is discarded by the builder (`graph.py:375-379`), `x_*` keys are
    preserved in the document and read by nobody, and `Session` carries no abort marker.

  So the honest routes are a closed-set extension with the `DESIGN.md` wording corrected, a
  trace-only record that leaves the store unchanged, or declining. What is **not** a route is
  relabelling a logic failure as transient to make the fixture load. Until the human author chooses,
  T1 and T2 stay unstarted and nothing under `traces/`, `src/`, `tests/` or `store/` has changed.

  Two findings the spec also got wrong, both the worker's: T2's planned assertion ("the abort is the
  session's terminal step **in the store**") is not assertable, because `ToolCall` carries no
  `at_step` — only `Retrieval` and `Decision` do — so the store can show a failed call and the absence
  of a decision, not an ordering; and T4's list omits `src/autopsy/report.py:59`, whose fixed
  `Unverified` line ("logic-failure-aborts is not") becomes false the moment the abort is demonstrated.

- **L5 (2026-12-03)** - The native review of this unit ran with four lenses on 765 changed lines
  (`review-041109a96ab0b70e`, tier high, budget 200) and returned two CRITICAL findings and five
  advisories. Both criticals were the same hole seen from two lenses: the abort validator searched
  forward to the error step that restates a logic failure and then only reported steps *after* it, so
  a decision or an effect could sit between the failed call and its restatement and still load. A third
  advisory named the neighbouring gap - an abort recorded on the `error` step alone skipped the check
  entirely - and it was fixed in the same correction rather than deferred, because it is the same rule.
  Corrected in `67d74fc`: the record of a logic failure is terminal, whichever step carries it, and the
  restating error step must be the immediately next step. Two tests observed RED first.

  **A trap this unit found, and it changes the freeze checklist.** `autopsy build` does not reproduce
  the committed bundle byte for byte: Relate names its internal parquet blobs per clone, so a rebuild
  answers the same rows and a different sha256 (observed: `37a9dbc3...` then `7a7d7fcd...` after one
  rebuild, 183 bytes of difference, same 31 nodes and 39 relationships). Consequences, both binding for
  M7: the frozen commit must never be rebuilt after the freeze, and the sha256 evidence in the closure
  record is measured around `verify` and `demo`, which read the bundle and never write it. `verify`
  compares normalized rows precisely because the bytes are not reproducible - that is now a stated
  boundary, not an accident.

  **Open advisories, none blocking, none reopening this review:** R2-001 (the report's `UNVERIFIED`
  line now states a positive result inside a section whose contract is to list gaps), R2-002 (the
  README's unverified list carries the same sentence), R2-003 (DESIGN's `at_step` wording blurs "the
  trace's terminal step" with "the store's last step node"). They are readability work for the next
  pass, not corrections of this candidate. R1-001 and R2-004 are closed by the correction itself.
