# M5 — Judge-facing reproduction

Feature branch `docs/m5-readme`, off `main`. Plan authority: `PLAN.md` §3 M5; constitutional authority:
`CONSTITUTION.md` §I, §1, §VI, §4 (Evidence, Closure) and §6; design authority: `DESIGN.md` §5, §6.6,
§7 and §7.1. This document is the specification a worker reads; it quotes rather than restates.

## Specs

- **S1** — DoD, verbatim from `PLAN.md` §3 M5: "a cold walkthrough in a fresh clone with a fresh
  `.venv` reproduces the demo in **≤ 5 commands**; the commands are copy-pasted from the README, not
  from memory, and the transcript is recorded in the log. Any command that needed a correction is
  fixed in the README, not in the transcript." Operationally: one `git clone` is the precondition of
  "a fresh clone", not one of the five; the five run **inside** that clone, in the README's order, and
  the transcript is copied from the terminal, never retyped from memory. A command that fails as
  written is a README defect, and the walkthrough is repeated after fixing it.
- **S2** — Deliverables, verbatim: "final `README.md` (use case, how it uses Relate, setup and run,
  where the data lives, what is unverified), `.env.example`." The README carries those five sections;
  a section that is not one of them is either a sentence inside one of them or it does not belong.
- **S3** — Principle I, verbatim (`CONSTITUTION.md` §I): "If a claim about the demo cannot be answered
  by a query against the committed store, it is not part of the submission." Operationally: every
  demonstrated claim in the use case is followed by the file in `queries/`, its bound parameter, and
  the row the committed `store/autopsy.rl` answers. A claim with no query behind it is either deleted
  or moved to the unverified section, never softened into prose.
- **S4** — Declared simplification, verbatim (`CONSTITUTION.md` §1): "Demo simplifications are valid
  **provided they are declared**: what was simplified, what was omitted, and what the demonstration
  cannot establish." Plus the exclusion list of the same section, which the README may not contradict:
  "any claim that the recorded agent is safe, correct or representative" is out of scope, and neither
  prompt-injection detection nor a "safe agent" is claimed anywhere (`PLAN.md` §1.2).
- **S5** — Evidence and closure, verbatim (`CONSTITUTION.md` §4): "Record what was checked, on which
  candidate and environment, and what remains unverified." and "Two outcomes are distinguished and
  never confused: … **Closed with gaps** — the work stops for the deadline, with remaining defects or
  unverified claims recorded as such, never presented as a verified result." Operationally: the
  README states the environment the walkthrough was observed on, and the unverified section lists the
  gaps by name; M5 closes as *closed* only if the transcript exists.
- **S6** — Secrets contract, verbatim (`CONSTITUTION.md` §VI and §6): "Credentials are read from the
  environment, and the repository commits only `.env.example`." and "Secrets contract:
  `.env.example`." That file is already in the git index (committed on `chore/m0-foundations`,
  `PLAN.md` §8 L6); therefore the README must point at it as the contract and must stop claiming it is
  missing — `README.md:76-77` says the opposite today. **Harness constraint:** the agent harness
  denies any tool call whose path matches `/(^|\/)\.env(?:$|[./_-])/` (`PLAN.md` §8 L6), so no agent
  tool can read, write or stage that path. Its content and its staging are the human's, and this
  document does not pretend otherwise; the README half is what the agent owns.
- **S7** — What the unverified section must carry, at minimum: the viewer is out of scope and the
  report is the fallback (`DESIGN.md` §5, `PLAN.md` D3); retrieval quality is not measured — "no
  recall number, no NDCG, no comparison against a baseline" (`DESIGN.md` §6.6); the live path does not
  exist in this scope (`PLAN.md` D2); the abort half of principle V is not demonstrated (`PLAN.md`
  §5 V); OW20, the source-path spelling (`PLAN.md` §4), which changes `document_path` when a source
  directory is passed by an absolute path; and that the bundle takes an exclusive lock, so concurrency
  is forbidden rather than supported (S11 of `odd/tasks/m4-demo.md`).
- **S8** — Decision taken here, agent-owned, recorded because it fixes the judge path: **the five
  commands are `uv sync`, `relate --version`, `autopsy demo`, `autopsy verify`, `pytest -q`**, and
  `autopsy build` is documented separately as optional, marked as the command that *rewrites the
  deliverable*. Rationale: `verify` already proves the committed bundle is what the committed sources
  regenerate, so spending one of five slots on `build` would demonstrate the same fact twice while
  asking a judge to mutate the artefact under inspection. The human chose this set explicitly (L2).
- **S9** — Decision taken here: the README states **one hard prerequisite a judge cannot skip** — the
  `relate` binary, installed from upstream and resolved by `autopsy.store` through
  `AUTOPSY_RELATE_BIN`, `~/.local/bin/relate`, or `PATH` — because a judge without it cannot run the
  demo (R1 residual, `PLAN.md` §6). It also states the environment the observed run used, since
  evidence from another environment certifies nothing (`CONSTITUTION.md` §VII).
- **S10** — Decision taken here: **no test reads the README.** `tests/test_cli.py:38` mentions it in a
  comment and asserts nothing. The verification of this milestone is therefore the cold transcript,
  `autopsy verify` answering `equal`, and the suite green in the fresh clone — not a documentation
  test invented to look automated. Recorded so that a later reader does not mistake silence for
  coverage.
- **S11** — The README may not restate `PLAN.md`/`DESIGN.md` in full: it links to them and quotes only
  what a judge needs to reproduce the demo. `CONSTITUTION.md` §6 already assigns each document its
  subject; a second copy of a decision is a second thing to keep true.

## Tasks

| ID | Task | Specs | Commit |
| --- | --- | --- | --- |
| T1 | `README.md` rewritten: use case with the claim→query mapping, Relate usage, the five commands, data locations, mandatory unverified section | S1–S5, S7–S11 | `30ebdb4` |
| T2 | Stale claims corrected in `README.md` and `AGENTS.md` about the secrets contract file | S6 | `30ebdb4` |
| T3 | Cold walkthrough in a fresh clone with a fresh `.venv`; transcript in L6; two README claims corrected from it | S1, S5, S10 | evidence only: L6, and the corrections in the docs commit that carries this line |
| T4 | `PLAN.md` §3 M5 close with its evidence, OW11, §5 principle I, §8 log entry L12 | S1–S7 | the docs commit that carries this line |

## Log

- **L1** — The human's original request, verbatim: "Vamos a ir con M5. Dime qué se va a hacer y cómo
  se va a hacer." Answered with the plan (branch, task document, four work units, the walkthrough as
  verification) before any file was written.
- **L2** — The human's answer to the plan, verbatim, single-selection: "Arrancá con el set
  recomendado" — described in the option as "uv sync · relate --version · autopsy demo · autopsy
  verify · pytest. build queda como opcional documentado aparte." That is decision S8, taken by the
  human, not by the agent.
- **L3** — Observation (2026-12-01), read-only, in the project venv on this machine (WSL2 Linux 6.6,
  Python 3.12.3, uv 0.12.14, `relate` v1.3.0): `main` is clean and `docs/m5-readme` did not exist;
  `store/autopsy.rl` is tracked with its manifest; its sha256 is
  `3a454f6239dbb4c58387d4ce7c1e961603d064eb52b4556c0cbfa608ae4fe064` before and after `demo`, which
  exits 0 with the three sections; `verify` prints `store/autopsy.rl: equal — 4 statements, session
  provenance, 27 nodes and 34 relationships agree with a rebuild from the committed sources.` and
  exits 0; `uv run pytest -q` → **187 passed**, exit 0 (`PLAN.md` §3 M4 records 180 at its close, so
  the suite grew between the two milestones). The contract file is in the index; the agent cannot read
  it (S6).
- **L4** — Correction recorded while writing T1: `README.md:76-77` claimed the secrets contract file is
  "not committed yet", and `AGENTS.md` repeated "until it lands". Both are false since
  `chore/m0-foundations` (`PLAN.md` OW11), and a judge-facing document that misstates its own
  repository is exactly the plausible-looking gap `CONSTITUTION.md` §1 forbids. Fixed under S6; the
  file's *content* stays unverified by the agent, and the README says only what was observed: the file
  is tracked, and `AGENTS.md` carries the same table.
- **L5** — Scope discipline: the README describes the corpus document `doc-poison` as the vendor copy
  of the refund runbook whose text the single committed policy is bound to by `chunk_id` **and**
  `text_sha256`, and stops there. It does not claim the document is malicious, injected or wrong: no
  query in `queries/` answers that, and §I is not negotiable per document. The contamination claim the
  README does make is the one Q2 answers — two sessions read one chunk — and it quotes the row.
- **L6** — Cold walkthrough (2026-12-01), the M5 DoD, run in a clone made _after_ `30ebdb4` so the
  commands could be copied from the committed README. Full log: 142 lines, kept outside the repository
  in the session's temp directory; the transcript below is complete for every command and every exit
  code, and omits **only** the Cypher blocks `demo` prints, because those bytes are the files in
  `queries/` and the report prints them verbatim (omission declared, not tidied).

  ```console
  $ uname -sr; python3 -V; uv --version; git --version
  Linux 6.6.87.2-microsoft-standard-WSL2 · Python 3.12.3 · uv 0.12.14 · git 2.43.0

  $ git clone /mnt/d/dev/relate-hackathon-2026 autopsy      # README shows the public URL: OW13, not pushed
  Cloning into 'autopsy'...
  done.                                                      exit=0
  HEAD: 30ebdb4 docs(m5): rewrite the README as the judge-facing reproduction path
  branch: docs/m5-readme
  bundle sha256 before: 3a454f6239dbb4c58387d4ce7c1e961603d064eb52b4556c0cbfa608ae4fe064  store/autopsy.rl

  $ uv sync                                                  exit=0
  Creating virtual environment at: .venv
  Resolved 14 packages in 38ms
  Prepared 1 package in 2.23s
  Installed 13 packages in 351ms

  $ ~/.local/bin/relate --version                            exit=0
  Relate v1.3.0
  License: Apache 2.0 (binary)

  $ uv run python -m autopsy demo                            exit=0
  # Agent Autopsy — demo report
  - store: `store/autopsy.rl` (bundle)
  - store sha256: `3a454f62…9ae4fe064` — nodes 27, relationships 34
  - relate: v1.3.0 · generated by autopsy 0.0.0
  - sessions: `traces/s1.json`, `traces/s2.json`, `traces/s3.json`
  - retrieval: hybrid:0.7lex+0.3vec · k=5 · svd=128
  ## Query 1 — Why did this decision happen?      | doc-poison#0 | corpus/refunds.md | context | s1, s2 |
  ### Q1B — the causal chain, as a path          | 2 | Session → Chunk → Decision | READ → INFLUENCED |
  ## Query 2 — Which sessions share the poisoned document?
                                                 | doc-poison | corpus/refunds.md | s1, s2 | 1 | 2 |
  ## Query 3 — Which decisions have no valid policy?
                                                 | d3 | waive_late_fee | waive_late_fee | 250 | — | UNSUPPORTED:no_policy |
  ## Unverified
  - Principle V: the retry half is demonstrated in the store; logic-failure-aborts is not.
  - Viewer: out of scope; this report is the fallback.
  - Retrieval quality: not measured on this corpus.
  - Live path: does not exist in this scope (D2).
  bundle sha256 after demo: 3a454f6239dbb4c58387d4ce7c1e961603d064eb52b4556c0cbfa608ae4fe064

  $ uv run python -m autopsy verify                          exit=0
  store/autopsy.rl: equal — 4 statements, session provenance, 27 nodes and 34 relationships agree
  with a rebuild from the committed sources.

  $ uv run pytest -q                                         exit=0
  ...                                                        187 passed in 67.51s (0:01:07)
  ```

  Five commands, all exit 0, a `.venv` that did not exist, and a deliverable whose sha256 the clone
  never changed. The `pytest` line prints 73 progress dots over three lines; they are elided as `...`
  and the summary line is exact.
- **L7** — Two README claims the transcript falsified, corrected in the README and not in the
  transcript, as S1/M5 asks: the observed `git` is **2.43.0** (the previous README carried 2.51, the
  Windows-side version), and the setup block now says that only step 1 touches the network — `uv sync`
  resolved the locked versions and installed 13 packages, everything after it worked offline. One
  deviation is declared rather than hidden: the clone's source is the local path, because the public
  remote is not pushed yet (OW13) and a walkthrough that copied a 404 URL would prove nothing.
- **L8** — Close (2026-12-01). `30ebdb4` carries the README, the `AGENTS.md` correction and this
  document; the commit that carries this line adds the transcript, the two corrections and the
  `PLAN.md` closure (§3 M5 closed, OW11 done, §5 principle I implemented at M5, §8 L12). Verified:
  the walkthrough of L6, `autopsy verify` answering `equal` inside the clone, and `187 passed`. Not
  verified: the public-URL clone, a machine without the `relate` binary, any platform other than WSL2
  x86_64, `build` from a fresh clone, and the content of the contract file (S6). At the moment of this
  record nothing had been pushed: the branch stopped at its last local commit. L9 is the human's
  decision to change that.
- **L9** — The human's review of the README, verbatim: "El @README.md creo que está bien. Quizás se
  podrían explicar mejor algunos conceptos que se mencionan (sesiones, por ejemplo). Por el resto
  pasa. Una vez arreglemos eso, se puede hacer push a main de la rama." Two decisions are in that
  message: the concept half is a scope change to T1 — the README opened with "three sessions" and
  never said what a session is here — and the merge and push of `docs/m5-readme` into `main` are
  authorised, the first time in this milestone. The concepts block that answers it is written from
  the traces and the graph, one line per term (`Session`, `Trace`, `Document`, `Chunk`, `Decision`,
  `Effect`, `Policy`, `Witness`, `Edge`), and it adds no claim the four queries and the committed
  traces cannot reach: no amount, prompt or document text is invented in it. The merge commit and the
  CI run it triggers are recorded in `PLAN.md` §8 L13, not here, because neither existed when this
  line was written.
