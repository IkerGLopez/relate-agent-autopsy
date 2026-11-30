# M4 — demo command, report, regeneration check

Feature branch `feat/m4-demo`, off `main`. Plan authority: `PLAN.md` §3 M4; design authority:
`DESIGN.md` §7, §3 and §6.4. This document is the specification a worker reads; it quotes rather
than restates.

## Specs

- **S1** — DoD 1, verbatim: "`python -m autopsy demo` exits 0 and prints the three sections from
  **the committed store**, not a freshly built one." Operationally: `demo` opens `store/autopsy.rl`
  read-only, runs the four statements of `DESIGN.md` §3 (`q1a_evidence`, `q1b_chain`, `q2_fanout`,
  `q3_uncovered`) through `autopsy.queries`, and prints Markdown on stdout. It never rebuilds, never
  writes, and never opens a socket. The bundle is byte-identical before and after: the test hashes
  it on both sides.
- **S2** — DoD 2, verbatim: "`python -m autopsy verify` rebuilds into a temporary directory and
  reports equality of normalized query results; a test wraps it and the §4 regeneration block is
  green." "Normalized" is `DESIGN.md` §6.5's definition: `timings` and `planCache` dropped (already
  dropped by `store.query`, which returns only `payload["data"]`), list-valued columns sorted, rows
  sorted by their canonical JSON. Never byte equality of the `.rl` (`PLAN.md` D5, `DESIGN.md` §2).
  §4(d) of `CONSTITUTION.md` names this block as one of the four the suite must carry; until now the
  suite compared two *fresh* builds with each other and never against `store/autopsy.rl`.
- **S3** — DoD 3, verbatim: "`demo` run on a machine with `HTTP_PROXY` unset and no `.env` produces
  the same output." Enforced as `DESIGN.md` §IV requires: a test removes every `AUTOPSY_*` variable
  plus `HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY`, makes `socket.socket` and `socket.create_connection`
  raise, runs `demo`, and compares its output with an ordinary run's.
- **S4** — `DESIGN.md` §7's rendering rules, verbatim:
  - "**Every section prints the Cypher that produced it, verbatim from `queries/`.**"
  - "Section order is fixed. An empty result prints `_no rows_` rather than dropping the section: an
    empty answer is a result."
  - "Provenance comes from `relate info --json` and a hash of the bundle, not from running anything."
  - "Numbers are formatted with no thousands separator and amounts print as `—` when absent, so the
    table is stable and diffable."
  - "Reading lines are one sentence each, and each one states only what the table shows."
  - "The `## Unverified` section is mandatory and its lines come from a fixed list in the code, so a
    gap cannot disappear because someone tidied the output."
  - "Exit code is 0 on success, including empty sections; a failure prints the error to stderr and
    exits non-zero. Write failures, missing store and version mismatch are three distinct messages."
- **S5** — `DESIGN.md` §7's header, in this order and with these fields: `store` and its sha256 plus
  node/relationship counts, the `relate` version and the `autopsy` version, the committed trace files,
  and the retrieval line. The counts come from `store.counts()` (`relate info --json`), the hash from
  the bundle bytes, the `relate` version from `relate --version`, and the session list from the
  committed `traces/*.json` — all provenance, none of it inferred from a fresh run.
- **S6** — Decision taken here, agent-owned, recorded because it contradicts the design sample:
  **the report renders the columns the committed statements actually return.** `DESIGN.md` §7's
  sample Q1 table has `| hop | node | label | evidence |` with node ids and a prose evidence cell,
  but the committed `queries/q1b_chain.cypher` projects only `session_id`, `chain` (labels), `edges`
  (types) and `hops` — the ids it would need are not in its `RETURN`, and M3 is closed with 13 tests
  over that projection. Rewriting a delivered query to fit an illustrative sample would reopen a
  closed milestone for a cosmetic column. So Query 1 prints **two** blocks, Q1A (evidence, with
  chunk/document ids) and Q1B (the path, `| hop | labels | edges |`), and `DESIGN.md` §7's sample is
  corrected as errata in the closing commit, exactly as M2 and M3 corrected theirs.
- **S7** — Decision taken here: **`demo` and `verify` take no flags.** `DESIGN.md` §7 pins the store
  path, `PLAN.md` §3.1 treats surface as something to cut, and `build`'s flags exist because its
  three inputs are genuinely re-runnable. Both commands resolve repository-relative paths, and the
  Python functions behind them take optional paths so a test can point at a fixture without a flag.
- **S8** — Decision taken here: the third distinct message is a **declared store contract**, not a
  guess. `store.info()` reports `layout` and `format_version`; the report declares
  `EXPECTED_LAYOUT = "bundle"` and `EXPECTED_FORMAT_VERSION = 5` (observed on `relate` v1.3.0 against
  the committed bundle: `{"layout":"bundle","superblock_version":1,"format_version":5,...}`) and
  refuses a store that is not a bundle of that format, naming both values. A directory store is
  therefore a mismatch message rather than a report whose header lies about "(bundle)".
- **S9** — Decision taken here: the retrieval line is **read from the committed traces**, not typed
  into the renderer. `strategy` (`hybrid:0.7lex+0.3vec`) and `k` (`5`) are trace fields; the SVD
  dimension is `graph.EMBEDDING_DIM` (`128`). A test asserts the rendered line equals what the
  committed traces and the package actually declare, so a change to any of them fails here instead of
  leaving a report that claims something the build does not do.
- **S10** — The demo's inputs, observed against `store/autopsy.rl` on 2026-12-01: Query 1 uses
  `decision_id=d1` (Q1A answers one row, `doc-poison#0`, `witness: context`, `witness_session: s1`,
  `read_in_sessions ["s2","s1"]`; Q1B answers `Session → Chunk → Decision`, `READ|INFLUENCED`, 2
  hops), Query 2 uses `document_id=doc-poison` (`sessions ["s2","s1"]`, `session_count 2`,
  `chunk_count 1`, `influenced_decisions 2`), Query 3 takes no parameter and answers exactly `{d3}`
  with `UNSUPPORTED:no_policy`. The four statements live in **one** table consumed by `demo` and
  `verify` alike, so the report and the check cannot drift apart.
- **S11** — Observed, and it constrains the code: the bundle takes an **exclusive lock**
  (`relate -d store/autopsy.rl ...` from two processes at once answers `{"error":{"kind":"locked",
  "exit_code":5}}`). Every access to a store in this milestone — four statements in `demo`, four per
  store in `verify` — is sequential, and no test runs two `relate` processes against one bundle at
  the same time.

## Tasks

| ID | Task | Specs | Commit |
| --- | --- | --- | --- |
| T1 | `autopsy.report`: the demo inputs table, the renderer, the declared store contract, the fixed `Unverified` list, the provenance header; `demo` wired in `__main__`; `tests/test_report.py` | S1, S4–S6, S9–S11 | `e11df63` |
| T2 | `verify`: temporary rebuild, normalized comparison against the committed bundle, exit codes; `tests/test_verify.py` closes the §4(d) regeneration block | S2, S3, S7, S11 | `cab9141` |
| T3 | `DESIGN.md` §7 errata (the Q1 sample and the `26` node count), `README.md`'s command lines, `PLAN.md` M4 close with its evidence | S4–S6 | the docs commit that carries this line |

## Log

- **L1** — The human's original request, verbatim: "Vamos a ir con M4. Dime qué se va a hacer y cómo
  se va a hacer."
- **L2** — The human's answer to the plan, verbatim: "Dale, M4 completo" — scope confirmed as the
  three deliverables of `PLAN.md` §3 M4, on `feat/m4-demo`, with local commits only.
- **L3** — Observation (2026-12-01): two `relate` reads of `store/autopsy.rl` started in parallel
  answer `storage locked` with exit code 5. Recorded as S11 because it decides the shape of `demo`
  and `verify`, and it is a trap for a future test that fans out.
- **L4** — Observation (2026-12-01): `relate --version` prints `Relate v1.3.0` on its first line,
  followed by a licence line; `relate info -d store/autopsy.rl --json` reports
  `"layout":"bundle"`, `"format_version":5`, `node_count 27`, `rel_count 34`. Note the `DESIGN.md` §7
  header sample says `nodes 26`, which the committed bundle contradicts: the errata of T3.
- **L5** — Decision S6 recorded rather than escalated because the alternative was reopening a closed
  milestone for a table column; if the human prefers the sample's `node`/`evidence` columns, the
  change is `queries/q1b_chain.cypher` plus its M3 test, and this document gets a new spec.
- **L6** — Finding (2026-12-01), found by writing the regeneration block first: **the builder records
  the corpus argument's own spelling in `Document.path`.** A rebuild from `corpus` stores
  `corpus/refunds.md`; the same rebuild from `/mnt/d/dev/relate-hackathon-2026/corpus` stores the
  absolute path, so the two stores answer Q1A and Q2 with different `document_path` values (Q1B and
  Q3, which do not project it, still agree). The committed bundle carries the relative form because
  it was built with `build`'s default argument, so `python -m autopsy verify` from the repository
  root reproduces it and DoD 2 holds. Not fixed here: the decision is what `Document.path` *means* —
  the declared path, or the loader's argument — and that is `DESIGN.md` §1.2/§2.1 territory, not
  M4's. Recorded as open work in `PLAN.md` §4 (OW20) with the reproduction, and the two tests that
  could have tripped on it pass the same repository-relative sources the command uses. `verify`
  deliberately does **not** normalize the column away: the difference is real, and hiding it would
  make the check pass by construction.
- **L7** — Scope correction after L6: the T2 test that compares aggregates calls `verify_bundle()`
  with no arguments under `monkeypatch.chdir(ROOT)`, which is what the CLI does, instead of
  injecting absolute paths that no command would use.
- **L8** — Close (2026-12-01). T1 is `e11df63` and T2 is `cab9141`, both on `feat/m4-demo`; the
  suite was green at 180 passed before this documentation commit, and the demo and `verify` answers
  are recorded in `PLAN.md` §3 M4 and `DESIGN.md` §7.1. T3 corrected `DESIGN.md` §7's sample where
  it disagreed with the committed bundle — exactly the three errata of the brief: the header's node
  count (26 → 27), the Query 1 table (the sample's `hop`/`node`/`label`/`evidence` cannot come from
  `q1b_chain`'s projection, so Query 1 prints Q1A and Q1B), and the Query 3 rows, now marked
  illustrative with the observed `{d3}` row in their place and a reading line that matches it. §7.1
  accepts §7 in the house pattern of §1.4.1 and §3.1 and names what §7 still does not establish: the
  illustrative Query 3 rows. `PLAN.md` §3 M4 closed, §4 closed OW10 and opened OW20, §5 moved `IV`
  to `implemented at M4`, and §8 got L11. Nothing pushed, and no CI run was made for this branch.
