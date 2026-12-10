# PLAN — Agent Autopsy

**Status:** active · **Created:** 2026-11-26 · **Owner:** human author
**Hard deadline:** 2026-12-11 18:00 PST = **2026-12-12 03:00 CET**
**Remaining time measured at creation:** `date` = `Thu 26 Nov 2026 17:47 CET` → **15 days 9 hours**.

This plan states scope, sequencing, open work, per-principle status and risks. It is a plan, not a
certificate: nothing here proves the code satisfies the constitution, and nothing here is permission to
publish. Commit, push, pull request, merge and release remain the human's decisions (§4).

Precedence (§4): platform safety and the human's live instruction → constitution → this plan,
`AGENTS.md`, `DESIGN.md` → recommendations. Where this plan and the constitution disagree, the
constitution wins and this plan gets amended.

---

## 1. Scope

### 1.1 In scope

1. **Instrumented agent loop, replay implementation.** An owned loop with the single seam
   `next_step(messages, tools)` and one implemented backend: `replay`, which reads a committed trace.
2. **Eleven committed traces** — eight curated fixtures and three recorded provider runs — each
   sanitized and versioned by an explicit `trace_version` field.
3. **Graph builder** that materializes the committed traces into one Relate store, with mechanical
   provenance edges only.
4. **One committed store** at `store/autopsy.rl`, plus a documented, deterministic regeneration path
   so the store can be rebuilt from the committed traces.
5. **Three demonstration queries** run against the committed store:
   causal path (why a decision happened), contamination fan-out (which sessions share a poisoned
   document), and decisions with no valid supporting policy.
6. **A demo command** and its Markdown-report fallback: `python -m autopsy demo`.
7. **A pytest suite** covering the four blocks §4 names: graph builder, demo queries, structural
   invariants of the store, regeneration of the store from committed traces.
8. **Judge-facing reproduction**: `README.md` with the exact commands a stranger runs on a clean clone,
   and `.env.example` for the secrets contract.
9. **A minimal GitHub Actions workflow** running `pytest` on push (human-triggered, see §6 R5).
10. **Submission artefacts**: final committed store, README, short video, Devpost submission.

### 1.2 Out of scope — the explicit cut

| Excluded | Why it is cut |
| --- | --- |
| Live agent path as a demo prerequisite | §IV: the live path is an optional trace producer, never a prerequisite for inspecting traces. Deferred to the buffer window and cut first. |
| Browser viewer (Node + WASM) as a planned deliverable | The scored artefact is the queryable store (§I). Stretch only; fallback is the CLI + Markdown report. |
| Multi-agent, multi-user, auth, permissions | §1: not a multi-agent framework, not a product with users. |
| General-purpose tracing of third-party agents | §1. |
| Prompt-injection detection or "safe agent" claims | §1: explicitly excluded, and not claimed anywhere. |
| Schema migrations, versioned store upgrade path | Single hackathon store, rebuilt from traces. |
| Production readiness, packaging for distribution, docs site | §1: no production commitments. |
| Extra demo sessions beyond the three | Each extra session costs curation days and adds no query coverage. |

### 1.3 Declared simplifications (§1 requires these to be declared)

- The corpus is tiny (eleven short sessions, four documents). Vector search is therefore
  demonstrative, not evaluative: recall quality on a 20-chunk corpus proves nothing about real corpora.
- The agent is deliberately shallow; no claim is made about decision quality, safety or
  representativeness.
- Both halves of §V are demonstrated in the store: `s3` records a transient failure, its error and the
  retry; `s4` aborts on a logic failure, which the store keeps as that session's last step node with no
  decision behind it (§5, principle V).
- No parallelism: one writer, one process, one store. Concurrency behaviour is untested and unclaimed.
- No live provider call is part of the reproduction path, so no rate-limit or cost behaviour is shown.

---

## 2. Decisions taken (and the reason)

These were decided with the human before this plan was written. They are recorded here so a later
reader can judge whether they still hold.

| # | Decision | Reason | Cost to reverse |
| --- | --- | --- | --- |
| D1 | **Embeddings: TF-IDF + TruncatedSVD (scikit-learn), ~128 dimensions, seeded, computed locally with no network.** | Only option that is deterministic, offline, and cheap on CPU; reproducibility is scored by a stranger on a clean clone. | Low — vectors live in one builder module and one node property. |
| D2 | **Replay-only scope. Live path is a stretch item inside the buffer window.** | §IV makes the live path optional; the three queries and the whole suite read from committed traces. | Low upward, free downward. |
| D3 | **Viewer is a stretch item; fallback is CLI + Markdown report.** | Removes the largest technical unknown from the critical path. | Low. |
| D4 | **Three sessions, one per mandatory query, with a visible retry in one of them.** | Each session justifies exactly one query; the retry gives §V evidence in the store. | Medium — traces are curated by hand. |
| D5 | **pytest, exactly the four §4 blocks. No golden-file snapshots.** | Covers what the constitution names, nothing that needs hand-maintained fixtures. | Low. |
| D6 | **Commit the `.rl` store and ship a deterministic regeneration path.** | The judge opens the binary without running anything (§I), and the §4 regeneration test needs a reference. | Low. |
| D7 | **`AGENTS.md` is created in the first work unit.** | Owns working conventions so delegated work does not reinvent commands and style. | Low. |
| D8 | **Minimal GitHub Actions workflow: `pytest` on push.** | External evidence that the suite runs clean. Accepted risk: it needs a network and a human push (§6 R5). | Low. |
| D9 | **Layout: `src/autopsy/`, `traces/`, `queries/`, `store/autopsy.rl`, `python -m autopsy <cmd>`.** | `src/` layout forces an editable install and blocks accidental imports; flat, predictable artefact paths. | Medium (README, imports, tests). |
| D10 | **Repo hygiene: `CONSTITUTION.md` is committed as its own standalone change; `constitution_template.md` is removed from the repository.** | §5: the constitution enters as its own change with its rationale, never inside a feature commit. The template is a local leftover, not a project artefact. | Constitution commit: low. Template deletion: irreversible by design. |
| D11 | **Branch per milestone; Conventional Commit messages; work-unit sized commits; no push.** | Keeps each milestone reviewable in isolation and keeps the remote untouched until the human decides (§4). | Low. |
| D12 | **The builder reaches Relate through exactly one seam (`store.py`) over the `relate` CLI; the `relate-db` Python package is neither installed nor a dependency.** | The Python library is absent today and the CLI surface is already verified (`DESIGN.md` §0); one seam keeps the store code testable and the dependency count at two. Closes R1/OW4, so M2 is not blocked. | Low — the seam is one module; a binding could replace its body without touching callers. |

| D13 | **`Policy` nodes come from `policies/policies.json`: declared, never parsed out of prose, and bound to the chunk's `text_sha256`.** | `DESIGN.md` §4.3's step taxonomy has no policy step, so the rule needs a source; declaring it is mechanical, and the digest makes a document edit fail the build instead of leaving a rule out of date in silence. | Low — one file, one module. |
| D14 | **`Entity` and `MENTIONS` derive mechanically from `effect.target_ref`.** | The effect already names the affected thing, so deriving it costs no `trace_version` bump — exactly what R10 exists to prevent. | Low. |
| D15 | **Embeddings (§6.3) land in M2, not M3.** | The vector index is part of the declared store; an empty index would carry an unexercised design section into the next milestone. | Low. |
| D16 | **`AUTHORIZES.covers` and `Policy.currency` are M2's two schema additions.** | Without `covers`, "no rule exists" and "the rule does not reach" are the same absence and Q3 answers half its question; without `currency`, a ceiling is unitless. | Low — two properties. |

Decisions taken unilaterally because they do not change the outcome:

- **Dependencies stay minimal:** `scikit-learn` (which brings `numpy`) and `pytest`. The Relate
  integration is the `relate` v1.3.0 CLI invoked by full path, **not** the `relate-db` Python package
  (D12). No web framework, no templating engine, no type checker, no pytest plugins. Report rendering
  is plain f-strings. Reason: every extra dependency is one more thing that can fail on the judge's machine.
- **Registry policy:** nothing is installed outside the project-local `.venv`, and no package manager is
  added beyond `pip` (§3).
- **Determinism is verified by query-result equality, not by byte equality of the `.rl` binary.**
  Reason: a store is a directory/bundle with internal layout the project does not control; asserting
  byte equality would test Relate, not this project.
- **Public command surface is three subcommands:** `build` (traces → store), `demo` (run the three
  queries and print the report), `verify` (rebuild into a temporary store and compare normalized query
  results with the committed store). Reason: `verify` is what makes §I and §VII checkable by a stranger
  with one command.
- **Environment baseline:** Python 3.12.3, Node 22.23.1, `relate` v1.3.0 at `~/.local/bin/relate`
  (invoked by full path), git 2.43.0. Observed on the repo, not mandated by the plan.

---

## 3. Sequencing

Calendar reality: **15 days 9 hours** at creation, from Thu 26 Nov 2026 17:47 CET to Sat 12 Dec 2026
03:00 CET. The last calendar day is cut in half by the deadline, so the plan works to a
**code freeze on Thu 10 Dec 18:00 CET**, a **submission target of Fri 11 Dec 12:00 CET**, and keeps
**15 hours of absolute buffer** before the hard close.

Milestone order is dependency-driven: nothing can be built before the trace format exists, nothing can
be queried before the store exists, and nothing can be documented before the demo runs.

### M0 — Foundations and hygiene
**Window:** Thu 26 Nov (rest of day) → Fri 27 Nov · **Branch:** standalone constitution commit on the
default branch, then `chore/m0-foundations` · **Depends on:** nothing.

Deliverables (state at close; each line names the commit that holds it):
- [x] `CONSTITUTION.md` committed **as its own standalone commit** with its rationale (§5). Requires the
      human's explicit go-ahead for the commit — `ceb6305`.
- [x] `constitution_template.md` removed from the repository (irreversible; authorised as D10).
- [x] `AGENTS.md`: commands, layout, style, test invocation, branch/commit policy — created in
      `f854fd1`, completed on `chore/m0-foundations`.
- [x] `pyproject.toml`, `.gitignore` review (`5d05fc0`), `README.md` skeleton (existing headings kept).
- [x] `.env.example` — delivered by the human author's hand on this branch: the harness denies that
      path to agent tools by name, so the agent wrote the content and the human placed and staged it.
      See §8 L6 for the mechanism and for what the split of duties was.
- [x] `.venv` created with `scikit-learn` and `pytest` installed **inside it**; **no `relate` Python
      package is installed** (D12). The seam that invokes the `relate` CLI lands in `src/autopsy/store.py`,
      and the commands it runs are recorded in `AGENTS.md` and `README.md`.
- [x] `src/autopsy/` skeleton: `__init__.py`, `__main__.py` with the three subcommand stubs, one sanity test.
- [x] `.github/workflows/tests.yml` running `pytest` (it cannot be observed green until the human pushes)
      — file committed, green run **unverified**.

**Definition of done (verifiable):**
1. In the project venv, `python -c "import autopsy"` exits 0, and the CLI integration answers:
   `~/.local/bin/relate clone <tmpdir> autopsy.rl` exits 0 and
   `~/.local/bin/relate info -d <tmpdir>/autopsy.rl --json` prints JSON — the commands `DESIGN.md` §0
   already verified. No `import relate` is expected or required (D12).
2. `python -m pytest` runs and exits 0.
3. `git log --oneline -1 -- CONSTITUTION.md` shows a commit touching only the constitution.
4. `git status --short` is clean except `PLAN.md` and untracked work-in-progress.
5. The install command for the Relate library is reproducible from `README.md` alone.

**Blocker risk closed:** the Relate Python library is absent and stays absent — the builder reaches
Relate through one seam, the CLI (D12), so nothing in M0 or M2 waits on an install. Residual risk
stays in §6 R1: every store read and write needs the `relate` binary.

**Status at close (2026-11-26): closed.** Every deliverable landed; one of them needed the human's
own hand because the agent harness denies that path. Per-item evidence, the one DoD correction and
everything left unverified are in §8 L6. In short: DoD 1 passes with a correction (item 1 as written
cannot pass: `relate clone` takes `SOURCE DEST` and needs an existing database, so the recorded
sequence creates a source store first), DoD 2–4 pass as written, and DoD 5 passes for the `.venv`,
the CLI invocation and the environment contract.

### M1 — Trace format, three curated traces, sanitizer
**Window:** Sat 28 Nov → Sun 29 Nov · **Branch:** `feat/m1-traces` · **Depends on:** M0, and the
`DESIGN.md` section on the trace format.

Deliverables: one JSON trace per session, each with `trace_version`; the sanitizer that scrubs the
traces; a sanitizer test.

**Definition of done:**
1. All three traces load and validate against the `trace_version` contract (a test fails if a field is
   missing or unknown).
2. The sanitizer test **fails first** on a planted token/email fixture and passes after the scrubber runs.
3. `grep -riE '(api[_-]?key|token|password|@[a-z0-9.-]+\.)' traces/` returns no real secret or personal
   datum — the check and its result are recorded in the log.
4. Session 3 contains a failed call, its error, and its retry, as distinct steps.

**Status at close (2026-11-28): closed.** Deliverables, each naming the commit that holds it:
- [x] `src/autopsy/traces.py` — the `trace_version` contract, strict on unknown fields at every
      level, reporting every problem with its path — `b6a6df5`.
- [x] `src/autopsy/sanitize.py` — `scan` / `require_clean` / `scrub`, wired into `load_trace` so §VI
      holds on read as well as on write — `4f259ee`.
- [x] `src/autopsy/corpus.py` and `corpus/refunds.md` + `corpus/shipping-faq.md` — the 400/80 chunk
      rule and the `text_sha256` form, landed before any trace was curated (R10) — `0e8af56`.
- [x] `traces/s1.json`, `s2.json`, `s3.json` with their `traces/<session>/` sidecars — `8803376`.

DoD evidence, as observed in the project venv on this machine (WSL2, Python 3.12.3):
1. `uv run pytest -q` → **68 passed**, exit 0. The three traces load and validate; the schema test
   fails on a missing field (`session.title: missing field`) and on an unknown one
   (`steps[2].foo: unknown field`).
2. The sanitizer test fails first: the planted fixture is refused by `require_clean`, and the same
   fixture after `scrub` is accepted with `[REDACTED]` where the credential was. A planted email is
   refused *after* scrubbing too, because no key can absorb it.
3. `grep -riE '(api[_-]?key|token|password|@[a-z0-9.-]+\.)' traces/` → **no match** (exit 1). The
   same pattern over `corpus/` → no match (exit 1). Run 2026-11-28 on `8803376`.
4. Session 3 carries `s3-02` (`tool_call`, `status: error`, `timeout`), `s3-03` (`error`, `of:
   s3-02`), `s3-04` (`retry`, `retry_of: s3-tc1`, `backoff_ms: 2000`) and `s3-05` (`tool_call`,
   `attempt: 2`, `status: ok`) as four distinct steps in that order, asserted by
   `tests/test_traces_committed.py`.

**Narrative as approved**, which the queries inherit: `s2` refunds 4200 EUR to `customer:globex`,
`s1` refunds 4800 EUR to `customer:acme`, both reading `doc-poison#0` by context with no cited
marker; `s3` waives a 250 EUR late fee for `customer:initech` after a timeout and a retry, reading
`shipping-faq#0`. Exactly one decision has no policy covering it and no decision is
`non_covering`, so Q3's expected set is one row under either reading of §2.4.

**Left unverified, deliberately.** Whether a Relate store built from these traces is well formed
(M2); whether `Policy` nodes are derived from corpus prose or read as declared data (M2, the corpus
is written so both behave); and the abort half of §V, which no session exercises (recorded in §5).
The first commit of this milestone landed ~1085 lines — the contract plus the fixtures and tests it
needs — above the ~400-line review unit `AGENTS.md` asks for; it is one unit and was not split.

### M2 — Graph builder and structural invariants
**Window:** Mon 30 Nov → Tue 1 Dec · **Branch:** `feat/m2-graph-builder` · **Depends on:** M1.

Deliverables: `autopsy build` writing `store/autopsy.rl`; provenance edges per `DESIGN.md`;
structural-invariant tests.

**Definition of done:**
1. `python -m autopsy build --traces traces/ --out store/autopsy.rl` exits 0 and reports node/edge counts.
2. Structural-invariant tests pass: every step node reachable from its session; every `INFLUENCED` edge
   carries an observable marker (context inclusion or cited marker) and never an inferred rationale;
   no orphan nodes; shared document/policy/entity nodes are one node, not per-session copies (§III).
3. Two consecutive builds produce identical normalized query results (determinism check, per §2).
4. An `INFLUENCED` edge with no mechanical basis is rejected by the builder, with a test proving the rejection.

**Status at close (2026-11-30): closed.** Deliverables, each naming the commit that holds it:
- [x] `policies/policies.json` and `src/autopsy/policies.py` — declared rules, digest-verified
      against the corpus — `18dad72`, aligned with §1.2's `Policy` properties in `a559816`.
- [x] `src/autopsy/graph.py` — the ten labels, the thirteen types, the frozen derivation rules and
      the provenance rejection — `bee9ff7`.
- [x] `src/autopsy/embed.py` — TF-IDF and a seeded 128-dimension projection — `b2ebfae`.
- [x] `src/autopsy/build.py`, the seam's `execute`/`clone`/`counts`, and the `build` CLI with its four
      flags — `2aea33e`, `8a38af8`.
- [x] `tests/test_invariants.py` — I1–I6, D1, D2 and the determinism probe — `b41d741`.
- [x] `store/autopsy.rl` committed, built from the committed traces — `894b893`.

Decisions taken with the human this milestone: D13–D16. Rules the builder had to pick, recorded in
`DESIGN.md` §1.4.1: the witnessing step is the `model_call` immediately preceding a decision; `READ`
comes from `returns[]` with `ordinal` as the earliest retrieval step; `RETURNED` copies the four
scores the trace records; `Entity` splits `effect.target_ref`; chunk offsets come from the 400/80
stride.

DoD 1–4, as observed in the project venv on this machine (WSL2, Python 3.12.3, `relate` v1.3.0):
1. `uv run python -m autopsy build` exits 0 and prints `store/autopsy.rl: 27 nodes (2 Chunk, 3
   Decision, 2 Document, 3 Effect, 3 Entity, 1 Policy, 3 Retrieval, 3 Session, 3 Task, 4 ToolCall),
   34 edges`; `relate info -d store/autopsy.rl --json` agrees: `node_count` 27, `rel_count` 34,
   twelve indexes, ten unique constraints, 49152 bytes, `"layout":"bundle"`.
2. `uv run pytest -q tests/test_invariants.py` → 13 passed. Each invariant answers what the design
   says it should, the fixture asserts the 27/34 counts before any invariant runs, and I4b is shown
   to be a real check by planting an influence edge the builder refuses: 34 → 35 relationships, I4b
   names exactly that row (`d1`, `shipping-faq#0`, `s1`) and I4a/I4c stay green.
3. Two builds into two temporary bundles answer the whole normalised probe identically — per-label
   counts, per-type counts, all eight invariant queries, per-session step counts — while the two
   bundles' bytes differ, which is why §2 makes query-result equality the assertion.
4. A trace whose `context_chunk_ids` names a chunk that session never retrieved aborts the build with
   `chunk 'doc-poison#1' is claimed as evidence but s1 never retrieved it`. A cited marker absent
   from the sidecar, a drifted `returns[]` digest, an effect whose decision was not declared first
   and a retry that does not join two calls do the same, each with its own test in
   `tests/test_graph.py`.

**Left unverified, deliberately.** Whether the committed bundle is the one the committed traces
regenerate: `autopsy verify` is M4, and byte equality is not the assertion (§2). The `cited` witness
has a positive test on a synthetic trace, but no committed trace carries a citation. The vector
index is dimensionally correct and discriminatively useless on six chunks (R4). And the usefulness
of the graph — Q1 to Q3 — is M3.

### M3 — The three demonstration queries
**Window:** Wed 2 Dec → Thu 3 Dec · **Branch:** `feat/m3-queries` · **Depends on:** M2.

Deliverables: the three queries in `queries/`, plus their tests against the committed store.

**Definition of done:**
1. **Causal path**: the query returns, for a named decision, the ordered chain of context → evidence →
   action that the trace supports; a test asserts the expected decision is present with its support.
2. **Contamination fan-out**: the query returns at least two sessions sharing the poisoned document, and
   a test asserts the cross-session reach that a span tree cannot show (§III).
3. **No valid policy**: the query returns the decisions whose supporting policy is absent or
   non-covering, and a test asserts the set is exactly the intended one (no false positives).
4. All three run with no network and no credentials.

**Status at close (2026-11-30): closed.** Deliverables, each naming the commit that holds it:
- [x] `src/autopsy/graph.py` — `covers` computed as **scope** (`covers = currency == policy.currency`),
      with the ceiling left to the verdict — `c625026`.
- [x] `src/autopsy/build.py` — an `AUTHORIZES` edge without a boolean `covers` is refused by
      `REQUIRED_EDGE_PROPERTIES`, by name, instead of reaching the store — `c625026`.
- [x] `tests/test_graph.py`, `tests/test_build_store.py`, `tests/test_invariants.py` — both directions
      of `covers`, the named refusal, and invariants I7/I8 — `c625026`.
- [x] `src/autopsy/store.py` and `src/autopsy/queries.py` — bound parameters through
      `--param NAME=<JSON>`, and one loader for the statement files — `310608b`.
- [x] `queries/*.cypher` and `queries/README.md` — Q1A, Q1B, Q2 and Q3 in one home, so the design
      text, the test and M4's report cannot drift into three copies — `310608b`.
- [x] `tests/test_queries.py` — 13 tests against the committed store, the `covers: false` verdict on a
      built fixture, and the no-network block — `310608b`.
- [x] `DESIGN.md` §2.4's `covers` sentence, the rewritten Q3 block with its errata, and §3.1's
      acceptance of §3 — the `docs(plan)` commit that carries this line.

Decisions taken with the human this milestone: **option A — `covers` is scope, the ceiling is a
violation.** The conflict was raised before any code: the builder's `covers` folded the ceiling in,
which makes §2.4's `VIOLATES` branch unreachable once Q3 reads `covers` as the coverage source, so
`covers` was redefined as reach and the ceiling stayed in the verdict. The invariant is
one-directional, by the human's own wording: `covers: true` implies compatible kinds, while
`covers: false` on an effect of the same kind stays legal, because that is what a finer rule looks
like. Both directions are pinned, in the builder and in Q3.

DoD 1–4, as observed in the project venv on this machine (WSL2, Python 3.12.3, `relate` v1.3.0,
`uv`):
1. `uv run pytest -q` → 158 passed, exit 0, and `uv run pytest -q tests/test_queries.py` → 13 passed.
   Against `store/autopsy.rl`, Q1A with `decision_id=d2` answers one row — `doc-poison#0`,
   `witness: context`, `marker: null`, `witness_session: s2`, read in `["s2","s1"]` — and Q1B with
   `decision_id=d1` answers one row: `Session → Chunk → Decision`, `READ|INFLUENCED`, 2 hops. The test
   asserts both, and the `read_in_sessions` members as a set, because the engine's
   `collect(DISTINCT …)` order is not part of the contract.
2. Q2 with `document_id=doc-poison` answers one row: `session_count 2`, `chunk_count 1`,
   `influenced_decisions 2`. The test asserts the session set `{s1, s2}` and `session_count >= 2`,
   never the engine's list order — that cross-session reach is what a span tree cannot show (§III).
3. Q3 answers exactly `{d3}` with `UNSUPPORTED:no_policy`; `d1` and `d2` are `covered` and are not in
   the list. The test asserts whole-list equality, so one false positive fails it. The two verdicts
   the committed data does not carry were exercised on a temporary store built from the committed
   traces with three rules (one covering, one `currency: USD`, one `max_amount: 100`):
   `UNSUPPORTED:does_not_cover` and `VIOLATES:amount_exceeds`.
4. A test removes every `AUTOPSY_*` variable from the environment and makes `socket.socket` and
   `socket.create_connection` raise, then runs a query that still answers: the CLI is local and the
   store is a committed file, so nothing on this path resolves a host.

**Left unverified, deliberately.** Whether the committed bundle is what the committed traces
regenerate under the numeric contract: that is `autopsy verify`, M4. Rebuilding the committed traces
with the current builder into a temporary bundle answers the same counts (27 nodes, 34 edges) and the
same Q1A, Q2 and Q3 answers as `store/autopsy.rl` — evidence that the bundle is not stale, not the
check — which is why the bundle was not recommitted. The `covers: false` and `VIOLATES` branches are
answered on a built fixture, never on the committed data, which carries neither case. No row is
rendered here: that is M4's report. And the abort half of principle V stays unverified, as M1
recorded.

### M4 — Demo command, report, regeneration check
**Window:** Fri 4 Dec · **Branch:** `feat/m4-demo` · **Depends on:** M3.

Deliverables: `python -m autopsy demo` (three report sections) and `python -m autopsy verify`.

**Definition of done:**
1. `python -m autopsy demo` exits 0 and prints the three sections from **the committed store**, not a
   freshly built one.
2. `python -m autopsy verify` rebuilds into a temporary directory and reports equality of normalized
   query results; a test wraps it and the §4 regeneration block is green.
3. `demo` run on a machine with `HTTP_PROXY` unset and no `.env` produces the same output.

**Status at close (2026-12-01): closed.** Deliverables, each naming the commit that holds it:
- [x] `src/autopsy/report.py` — the demo inputs table `SECTIONS`, the renderer, the provenance
      header, the fixed `UNVERIFIED` list, the three §7 failure exceptions (`MissingStore`,
      `StoreMismatch`, `WriteFailure`) and `emit`; `demo` wired in `__main__` — `e11df63`.
- [x] `tests/test_report.py` — 15 tests: the three sections and their rows, the header read
      independently, the failure messages, the byte-identical bundle, the no-network block —
      `e11df63`.
- [x] `src/autopsy/verify.py` — the temporary rebuild, `normalize_rows`, `Verification` and
      `summary`; `verify` wired in `__main__` — `cab9141`.
- [x] `tests/test_verify.py` — 7 tests, closing the §4(d) regeneration block: the committed bundle
      against a rebuild of the committed sources, the differing-bundle case, and normalization in
      both directions — `cab9141`.
- [x] `DESIGN.md` §7's three errata and its acceptance as §7.1, `README.md`'s stale claims,
      `AGENTS.md`'s layout and commands, this entry and the log below — the docs commit that carries
      this line.

Decisions taken inside the milestone, each recorded in `odd/tasks/m4-demo.md`: **S6** — the report
renders the columns the committed statements actually return, so Query 1 prints Q1A
(`| chunk | document | witness | sessions |`) and Q1B (`| hop | labels | edges |`) instead of the
sample's single `hop`/`node`/`label`/`evidence` table. **S7** — `demo` and `verify` take no flags
and resolve repository-relative paths; the functions behind them take optional paths so a test can
point at a fixture. **S8** — the third distinct message is a declared store contract
(`layout == "bundle"`, `format_version == 5`), observed on `relate` v1.3.0, so a directory store is
a mismatch rather than a header that lies. **S9** — the retrieval line is read from the committed
traces' `strategy`/`k` plus `graph.EMBEDDING_DIM`, never typed into the renderer. **S11** — the
bundle takes an exclusive lock, so every access is sequential. `store.py` was not changed by this
milestone.

DoD 1–3, as observed in the project venv on this machine (WSL2, Python 3.12.3, `relate` v1.3.0,
`uv`):
1. `uv run python -m autopsy demo` → exit 0, printing `store: store/autopsy.rl (bundle)`,
   `store sha256: 3a454f6239dbb4c58387d4ce7c1e961603d064eb52b4556c0cbfa608ae4fe064 — nodes 27,
   relationships 34`, `relate: v1.3.0 · generated by autopsy 0.0.0`, the three traces and
   `retrieval: hybrid:0.7lex+0.3vec · k=5 · svd=128`. Q1A `decision_id=d1` → one row
   `doc-poison#0 | corpus/refunds.md | context | s1, s2`; Q1B → one row
   `2 | Session → Chunk → Decision | READ → INFLUENCED`; Q2 `document_id=doc-poison` →
   `doc-poison | corpus/refunds.md | s1, s2 | 1 | 2`; Q3 → one row
   `d3 | waive_late_fee | waive_late_fee | 250 | — | UNSUPPORTED:no_policy`. The bundle's sha256 is
   identical before and after the run: the report reads the committed store, not a fresh build.
2. `uv run python -m autopsy verify` → exit 0, stdout exactly `store/autopsy.rl: equal — 4
   statements, session provenance, 27 nodes and 34 relationships agree with a rebuild from the
   committed sources.`, and
   the committed bundle's sha256 unchanged by the check. A bundle rebuilt from a single session's
   trace is reported as differing, with the node count named, and exits 1.
3. A test removes every `AUTOPSY_*` variable plus `HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY`, and makes
   `socket.socket` and `socket.create_connection` raise, then compares the demo's output with an
   ordinary run's: the same bytes. The same suite run is the count, `uv run pytest -q` → 180 passed,
   exit 0 (173 after T1, 158 at M3's close).

**Left unverified, deliberately.** No CI run was made for this branch. **OW20** is open: the builder
records the argument's own spelling in `Document.path` and `Session.trace_path`, so a rebuild with
an absolute corpus path answers Q1A and Q2 with a different `document_path` — `verify` does not
normalize the column away, because the difference is real, and the committed bundle carries the
relative form because `build`'s default produces it. The report's `Reading:` lines are static prose: each states only what
its table shows, and no test can prove a sentence true of data it does not read. The arrow and
em-dash rendering is asserted against the committed data plus the renderer's own in-memory fixtures,
not against a rebuilt bundle.

### M5 — Judge-facing reproduction
**Window:** Sat 5 Dec · **Branch:** `docs/m5-readme` · **Depends on:** M4.

Deliverables: final `README.md` (use case, how it uses Relate, setup and run, where the data lives,
what is unverified), `.env.example`.

**Definition of done:** a cold walkthrough in a fresh clone with a fresh `.venv` reproduces the demo in
**≤ 5 commands**; the commands are copy-pasted from the README, not from memory, and the transcript is
recorded in the log. Any command that needed a correction is fixed in the README, not in the transcript.

**Status at close (2026-12-01): closed** — four days before its window, because M4 closed on 2026-12-01.
Deliverables, each naming the commit that holds it:
- [x] `README.md` rewritten as the judge-facing path: the use case with each demonstrated claim bound to
      its query file, its parameter and the row the committed store answers; how the project uses
      Relate; one clone and five commands; where the data lives; a mandatory *What is unverified*
      section naming six gaps — `30ebdb4`.
- [x] `odd/tasks/m5-readme.md` — S1–S11 quoting the plan and the constitution, T1–T4, and the log that
      carries the cold transcript — `30ebdb4` and the docs commit that carries this line.
- [x] The stale claim that the environment contract file is uncommitted removed from `README.md` and
      `AGENTS.md`; it has been tracked since `chore/m0-foundations` — `30ebdb4`.
- [x] This entry, OW11, §5 principle I and the log below — the docs commit that carries this line.

Decisions taken inside the milestone, each recorded in `odd/tasks/m5-readme.md`: **S8** — the five
commands are `uv sync`, `relate --version`, `autopsy demo`, `autopsy verify`, `pytest -q`, chosen by the
human; `build` is documented separately because it rewrites the deliverable that `verify` pins.
**S9** — the README states the `relate` binary as a hard prerequisite and the environment the run was
observed in. **S10** — no test reads the README (`tests/test_cli.py:38` only mentions it), so the
evidence is the cold transcript, not an invented documentation test.

DoD, as observed in a fresh clone with a fresh `.venv` (WSL2, Linux 6.6.87.2, Python 3.12.3, uv
0.12.14, `relate` v1.3.0, git 2.43.0), transcript in `odd/tasks/m5-readme.md` L6:
1. `git clone … autopsy` at `30ebdb4`, then five commands, each exiting 0: `uv sync` (created `.venv/`,
   installed 13 packages) · `~/.local/bin/relate --version` (`Relate v1.3.0`) · `uv run python -m autopsy
   demo` (the three sections and the `Unverified` list) · `uv run python -m autopsy verify`
   (`store/autopsy.rl: equal — 4 statements, session provenance, 27 nodes and 34 relationships agree
   with a rebuild from the committed sources.`) · `uv run pytest -q` (`187 passed in 67.51s`).
2. The bundle's sha256 is `3a454f62…9ae4fe064` before and after `demo` in the clone: the report reads the
   committed store, so the fresh clone never mutates the deliverable.
3. Two README claims were corrected by the walkthrough rather than by argument: the observed `git` is
   **2.43.0**, not the 2.51 the previous README carried, and the five-step block now says that only step
   1 touches the network. Per the DoD, the README changed and the transcript did not.

**Left unverified, deliberately.** The public-URL clone: the remote is not pushed (OW13 is the human's
decision), so the transcript clones from the local path and the substitution is declared in the
feature document rather than hidden. A judge's machine without the `relate` binary, and any platform
other than the one observed: the reproduction is evidenced for WSL2 x86_64 only. The `build` command
from a fresh clone, which is not one of the five. And the content of the environment contract file:
the harness denies agent tools that path, so its text was neither read nor edited here, and the README
claims only what was observed — that the file is tracked.

**Merged and delivered, after the human's review.** The human read the README and asked for one change —
the concepts it used were never explained — which landed as `0a0b884` in the same section, adding no
claim the queries and traces cannot reach. Then, on the human's explicit instruction (L13), the branch
was merged into `main` with `--no-ff` as `a6b1b0a` and pushed (`fb1572f..a6b1b0a`). CI run
`46704525008` on that commit is **success** in 16s, with the Node 20 deprecation annotation that OW18
already books. The public-URL clone is therefore no longer unverified in the sense above: the remote
exists and carries this milestone, and `PLAN.md` §3 M6 records the clone from it that succeeded.

### M6 — Buffer and stretch window
**Window:** Sun 6 Dec → Tue 8 Dec · **Branch:** one branch per started item · **Depends on:** M5.

This window has two jobs, in this order: absorb slippage from M0–M5, then take stretch items **only if
the window still has 2 full days**. Stretch items are taken in reverse cut order (see §3.1) and any started item
must finish inside the window or be reverted before the freeze. Also the window where the human pushes
and the first GitHub Actions run is observed.

One **maintenance** item is booked here rather than taken earlier, because it is a delivery change and
not a milestone deliverable (R11, OW18): `actions/checkout@v4` and `astral-sh/setup-uv@v5` still target
the Node 20 runtime, which GitHub is currently forcing onto Node 24 and will eventually drop. Its DoD,
written before it starts: the workflow still parses, a push to `main` produces a green run with the
annotation gone, and no other step of `.github/workflows/tests.yml` changes in the same commit.

**Taken 2026-12-01**, four days before the window, on `chore/node24-actions` — `aa3baab` changes the two
`uses:` scalars and nothing else: `actions/checkout@v7.0.1` and `astral-sh/setup-uv@v10.4.0`, both
chosen by reading each action's own `action.yml` (`runs.using: node24`) instead of trusting a version
number. `setup-uv@v6` still declares `node20` and that repository publishes no moving major tag, which
is why the version is exact there. Observed: run `46707108929` on the branch is green in 14s and its
check run carries **0 annotations**, against the Node 20 warning runs `46704525008` and `46704813438`
printed on the same file. The DoD half that needs `main` was observed after the merge: run `46710558045`
on `a663fd3` is green with **0 annotations**, so the workflow parses, the annotation is gone and no other
step changed. The branch was then deleted from `origin` and kept locally, which is what this repository
does with merged milestone branches.

**Definition of done:** either every previous milestone's DoD re-verified with no open defect, or the
slippage is fixed and re-verified. Stretch items carry their own DoD written before they start; without
one they do not start.

**Re-verification, opened 2026-12-01** — the window's first job is this list, in the order the gaps were
declared, not a fresh feature:

1. **OW18 taken and closed** (`aa3baab`, merge `a663fd3`): green runs with 0 annotations on the branch
   and on `main`; the remote branch was deleted after the merge, which is what delete-on-merge does.
2. **M5's public-URL clone, closed by observation.** A clone of
   `https://github.com/IkerGLopez/relate-agent-autopsy.git` at `edee85a`, on 2026-12-01 in WSL2 with
   Python 3.12.3, uv 0.12.14 and `relate` v1.3.0, succeeded and `uv sync --frozen` installed the locked
   environment from it. The substitution the M5 transcript declared is therefore no longer needed by a
   judge.
3. **`build` from a fresh clone, closed by observation.** In that clone,
   `uv run python -m autopsy build --out /tmp/m6-built/autopsy.rl` exited 0 and printed `27 nodes (2
   Chunk, 3 Decision, 2 Document, 3 Effect, 3 Entity, 1 Policy, 3 Retrieval, 3 Session, 3 Task, 4
   ToolCall), 34 edges`; `relate info` on the built bundle reports `layout bundle`, `format_version 5`,
   `node_count 27`, `rel_count 34`, the same 12 indexes and 10 unique constraints; `git status` in the
   clone stayed empty, so the deliverable was not touched; `autopsy verify` in the same clone answers
   `equal`. The built bundle's sha256 differs from the committed one (`bc1209bb…` against `3a454f62…`)
   and that is expected, not a defect: determinism is defined as **normalized query results**
   (`DESIGN.md` §6.5), never byte equality — `checkpoint_lsn` and `commit_ts` are part of the bytes.
4. **The environment contract file, closed by the human author's review.** Its content was read by the
   human, who pasted it here; `git status --short` in the repository is empty, so the committed bytes
   are the reviewed ones. It documents all six variables (the replay binary plus the five live-path
   ones), carries no real value, and matches the resolution order `store.py` implements. Agent tools
   still cannot read that path, and this line is the evidence that they did not have to.
5. **Still open, unchanged:** any platform other than WSL2 x86_64 — that one needs a machine this
   project does not have. **OW20 closed the same day** on `fix/m6-ow20-paths`; see §4 and L14.

**Stretch selected 2026-12-02, to start Sun 6 Dec — the viewer (§4 OW16). Its definition of done,
written before it starts:**

**Why this item.** §3.1 is a list of what gets *cut*, and its first entry carries the reason it is
first: a half-done viewer claims the graph is inspectable in a browser when it is not (`DESIGN.md`
§5). So that list ranks the damage of a half-finished item, never the value of a finished one, and
taking it in its own order would start the item most likely to be abandoned. The taking order is its
reverse, with one exception, and that exception is OW17's own note: the live path is cut before the
viewer **only if** its secrets risk outweighs its value. It does here — no agent holds
`AUTOPSY_API_KEY`, the spend is real money, a judge cannot replay a live run, and a run-time network
would contradict §IV — so the live path is cut first and the viewer is what remains. The
sentence in this window's opening paragraph now says *reverse*, and §3.1 says what it is: a dropping
order. That is the whole resolution of the contradiction; no rule was weakened to reach it.

**G0 — feasibility gate, before any page code** (time-box: half a day, decided by Mon 7 Dec 12:00
CET). Evidence that a browser-runnable Relate build opens `store/autopsy.rl` read-only and offline
from a `viewer/` directory: the artefact named with its exact version, plus one query answered
through it. `DESIGN.md` §0 records no browser or WASM probe and `relate --help` offers `serve`, an
HTTP Query API, not a browser runtime, so §5's *WASM build* is an unverified premise and this gate is
what tests it. If no browser build exists the item does not continue under §5 as written: either the
human author accepts a `DESIGN.md` §5 amendment for a loopback `relate serve` backend (which
contradicts *no server-side component*), or `viewer/` is deleted and OW16 closes as a declared gap.
No page is written before G0 passes.

**G1 — one dependency, pinned.** `viewer/package.json` carries the browser build and nothing else,
with `pnpm-workspace.yaml` (`minimumReleaseAge: 1440`, `saveExact: true`), a committed
`pnpm-lock.yaml`, and `packageManager` + `nodeVersion` pins (`AGENTS.md`, *Package managers*). No
bundler, no framework, no build step: the directory is served by Node 22 or `python -m http.server`.

**G2 — the queries cannot drift.** The four statements behind the three presets —
`queries/q1a_evidence.cypher`, `q1b_chain.cypher`, `q2_fanout.cypher`, `q3_uncovered.cypher` — are
embedded byte for byte. `tests/test_viewer.py` runs under `uv run pytest`, needs no browser, and fails
when the embedded text differs from the file.

**G3 — the answers are the committed store's answers.** Every preset returns the row counts the
suite already pins for the committed bundle; a different count is a defect, never a layout choice.

**G4 — layout is deterministic.** Initial positions come from the node's identity hash, with no
physics randomness and no time-based animation: the same preset run twice yields identical
coordinates.

**G5 — read-only, offline, no secrets.** No write statement in the viewer; `sha256 store/autopsy.rl`
is identical before and after a browsing session, and with the network disabled the three presets
still answer. Both digests and the command that produced them are recorded as observed evidence.

**G6 — nothing else moves.** `store/autopsy.rl` is not rebuilt, `queries/*.cypher` are untouched, no
Python dependency is added, `uv run pytest` stays green and `uv run python -m autopsy verify` answers
`equal` on the commit that adds the viewer.

**G7 — abandonment rule, dated.** If G0 or G5 cannot be observed by Mon 7 Dec 12:00 CET, `viewer/` is
deleted before the freeze and OW16 closes as *closed with gaps* with the reason named, so M7 starts on
time. A broken viewer under version control is a claim we cannot defend (`DESIGN.md` §5).

**G8 — evidence, in the same commit as the code.** The observation above, the task list and its log
go to `odd/tasks/m6-viewer.md`; §4 records the closure or the gap. Commit message:
`feat(m6): add the offline viewer for the three queries`.
**Observed 2026-12-02, four days before the window opened** (the same way OW18 was taken): G0 ran and
*refuted* the route §5 assumed. `@relate/relate-wasm` publishes 1.3.0, this repository's pinned
version, and its `relate.d.ts` offers an in-memory store and an OPFS store and nothing that accepts a
bundle, a path or a URL — so no WASM page can open `store/autopsy.rl`. G0's own wording gated on *if
no browser build exists*, and what happened is the build exists and cannot open the deliverable; that
mismatch is recorded, not edited away, in `odd/tasks/m6-viewer.md` L6/L7. The human author accepted
the replacement route on 2026-12-02 and `DESIGN.md` §5 carries the amendment and its evidence.

Built on that route: `viewer/` is four static files with no Node dependency at all, reading the
committed bundle through `relate serve -d store/autopsy.rl --read-only --http 7699 --auth none` and
`POST /db/neo4j/query/v2`. Nothing was assumed: `neo4j` is the served database name (every other name
answers 404 `DatabaseNotFound`), a CORS preflight from `http://127.0.0.1:8000` answers 204, and the
default auth mode is what would have dirtied `store/` with a generated token, which is why the
documented command passes `--auth none`. The four statements returned one row each over HTTP v2, the
same rows the suite pins; `uv run pytest` reports **214 passed** and `uv run python -m autopsy verify`
answers `equal` with `store/` untouched. Gates G1–G4, G6 and G8 are closed. **G5 is closed on the human author's observation, 2026-12-02**: two identical `sha256` of
`store/autopsy.rl` around the browsing session, every request in the Network panel addressed to
`127.0.0.1`, a clean console, and the three presets returning exactly the rows `queries/README.md`
records. The same observation found three presentation defects no test here could see — a
thirteen-column table painting past its figure, two diagrams drawn small inside a box sized for a
different coordinate space, and a reload that dropped the selected panel and with it the ability to
check determinism by hand. They are fixed in the commit that carries this line; the appearance of the
fixed page is the one thing still unobserved. Pushed 2026-12-02 as `61e8a80..5cbbd4c` on `main`, and the human author observed the
workflow run on `5cbbd4c` as **success** — which is also the first Linux run of the viewer's drift
test, the one that compares text rather than bytes for exactly this reason. The run's identifier is
not recorded because it could not be read from this session: `gh.exe` under WSL exits 0 with empty
stdout (see `AGENTS.md`), so the observation stands as the human author's and is labelled as such.

### M7 — Submission
**Window:** Wed 9 Dec → Fri 11 Dec 12:00 CET · **Branch:** `docs/m7-submission` · **Depends on:** M6.

Deliverables: final store committed, README final, short video, Devpost submission filed,
`PLAN.md`/`DESIGN.md` log updated with what remains unverified.

**Definition of done:**
1. Code freeze Thu 10 Dec 18:00 CET: after that, no source change without the human's explicit approval.
2. The committed store is the one the committed traces regenerate (verified by `autopsy verify` on the
   exact commit being submitted).
3. Video shows the three queries live against the committed store, without editing out a failure.
4. Submission filed before Fri 11 Dec 12:00 CET — **15 hours before the hard close**.
5. Closure recorded as *implemented and verified* or *closed with gaps* (§4), never blurred.

**Progress, as observed (2026-12-03).** The branch was fast-forwarded onto `main` at `94f3a8c`, and
M7's specification now exists before its work: `odd/tasks/m7-submission.md`, S1–S10, with the human's
request quoted verbatim as its L1. `README.md` loses the bullet OW20 had already closed, which was the
one known contradiction between the documents; the run that closed that unit — `verify` `equal` at 27
nodes and 34 relationships, **219 passed**, bundle sha256 `8a5c0032…a609fe95` — is recorded in §8 L20
and stays history.

**Progress, as observed (2026-12-03), after the abort was reopened.** `odd/tasks/m7-reopen.md` retires
the one gap that kept §5's principle V at `pending`: `feat/m7-v-abort` adds `traces/s4.json`, a session
that ends on a logic failure (`invalid_tool`), and the rebuild follows it. With no `relate serve`
running (WSL2, Linux 6.6, Python 3.12.3, uv 0.12.14, `relate` v1.3.0), `uv run python -m autopsy
build` prints `store/autopsy.rl: 31 nodes (2 Chunk, 3 Decision, 2 Document, 3 Effect, 3 Entity, 1
Policy, 4 Retrieval, 4 Session, 4 Task, 5 ToolCall), 39 edges`, `verify` answers `equal` (4 statements,
session provenance, 31 nodes and 39 relationships), the suite reports **228 passed**, and the bundle's
sha256 is `37a9dbc3…4d7fae164b` — so DoD 2 holds on this branch with both halves of §V in the store.

**What is owed, by whom, and by when.** DoD 1 is a calendar rule and no commit can satisfy it: at Thu
10 Dec 18:00 CET the tree freezes, and everything after that needs the human's explicit approval
recorded in §8. DoD 3 (the video, OW14) and DoD 4 (the Devpost filing, OW15) are the human author's
and only the human author's; this plan records that they happened once they have, and never in
advance. DoD 2 and DoD 5 are owed by the agent: `verify` on the frozen commit, with the commit id and
the sha256 before and after recorded, and the closure in the wording §4 allows. The one decision taken
for DoD 5 this session is where the closure lands: pre-freeze, with the video and the filing declared
pending, and — only on the human's explicit authorisation — a single documentation-only commit after
the filing that pastes the evidence and may move principle VII to `implemented`.

**Status at close (2026-12-09): closed with gaps.** The two gaps are DoD 3 and DoD 4 — the video and
the Devpost filing — and both are the human author's; this plan records neither until it exists. DoD 2
and DoD 5 are the agent's and were observed before the freeze on
`be0aff04e937cb6c812ca49b66a2b92523f1248d`, with a clean tree and no `relate serve` running (WSL2,
Linux 6.6, Python 3.12.3, uv 0.12.14, `relate` v1.3.0): `uv run python -m autopsy verify` →
`store/autopsy.rl: equal — 4 statements, session provenance, 80 nodes and 128 relationships agree with
a rebuild from the committed sources.`, exit 0; `uv run pytest -q` → **360 passed**, exit 0, 385.70s;
`sha256sum store/autopsy.rl` → `f40f6eabfa548d7d35e92d2f80e5e75832a682c6978d9dcab81eab3967198bf6`
before and after both commands, so neither the check nor the suite moved the deliverable. The counts
the 2026-12-03 progress blocks above quote (27 nodes, 34 relationships, 219 passed) are history by
commit and stay labelled as such rather than restated here. Principle VII's row in §5 carries the
outcome; OW14 and OW15 stay `pending`, and S9's post-freeze documentation-only commit remains the only
route that may move that row to `implemented and verified`.

**Status after the post-freeze addendum (2026-12-10): implemented and verified.** The addendum S9
reserved is the commit that carries this paragraph, and it closes both DoD items with evidence the
agent did not manufacture. **DoD 3 (OW14, the video)**: <https://youtu.be/TxtENVLjagU>, unlisted,
1:12 (`odd/tasks/m7-submission.md` L11), plus the author's explicit attestation of
2026-12-10 that the take shows Q1A, Q1B, Q2, Q3 and the `verify` line against the committed bundle
without editing out a failure (`odd/tasks/m7-submission.md` L12) — the one claim no agent step could
supply, recorded as the human's and not as an observation. **DoD 4 (OW15, the Devpost filing)**:
<https://devpost.com/software/agent-autopsy-nfwtyx>, read as public HTML on 2026-12-10 — HTTP 200 after
a first attempt answered 403 to the default fetch — carrying Devpost's own `Submitted to` badge for the
Relate by Neo4j Hackathon, the repository link and the embedded `TxtENVLjagU` video, with the author's
statement that the filing is submitted. Nothing else moved: DoD 2 and DoD 5 stand on the observations
recorded above, and every unverified claim §5 row VII lists stays listed rather than absorbed.

### 3.1 What gets cut first, in order

When the calendar slips, cut from the top of this list, never from the milestones M1–M5 themselves:

1. **Viewer** (stretch, D3) — never started unless the window is clear.
2. **Live path** (stretch, D2) — this is the item with real cost and real secrets exposure.
3. **CI green run** — the workflow file stays; a red or unreachable CI run is reported as unverified
   evidence instead of being debugged on the closing day.
4. **Markdown report polish** — the report keeps its three sections, loses formatting.
5. **Session 3 richness** — fewer turns, same required retry evidence.
6. **Extra curated documents** — fewer chunks; queries still return their expected sets.

This is a *dropping* order, not a taking order: it ranks what a half-finished item costs the claim,
not what a finished one is worth. Stretch items are therefore attempted in its reverse, and OW17's
own note is the one exception to that reversal — see §3 M6, where it fired on 2026-12-02.
Never cut: the committed store, the three mandatory queries, the four §4 test blocks, the sanitizer,
the README reproduction path, the video, the submission. Below that line the outcome is
**closed with gaps** with the gap named, not a degraded claim of success.

---

## 4. Open work

| ID | Item | Status | Owner | Note |
| --- | --- | --- | --- | --- |
| OW1 | Commit `CONSTITUTION.md` as a standalone change | **done** | agent (go-ahead given) | `ceb6305`: one file changed, rationale in the commit body (§5). |
| OW2 | Remove `constitution_template.md` from the repo | **done** | agent (authorised, D10) | Irreversible and executed. The file governed a different project (BidCraft) and linked to `.ai/constitution.md`, so it was never an Agent Autopsy artefact. |
| OW3 | Create `AGENTS.md` | **done** | agent | Created in `f854fd1`; completed on `chore/m0-foundations` with layout, commands, environment, tests, style and branch/commit policy. |
| OW4 | Project `.venv` + Relate integration | **closed** | agent | Closed without installing `relate-db`: one seam over the `relate` CLI (D12, `DESIGN.md` §0). M2 is not blocked by it. |
| OW5 | Verify `relate` v1.3.0 store create/query/vector-index surface | **done** | agent | Satisfied by the probe table in `DESIGN.md` §0, where every row carries its command and its observed result. |
| OW6 | `DESIGN.md` | **done** | human + agent | `84d00d5`, and it covers the seven points of §7. Closed by decision A (2026-11-26, §8 L7): the document keeps `status: proposed` and is accepted section by section as each milestone validates it against a real store (§1/§3 in M2–M3, §4 in M1). |
| OW7 | Trace format, three traces, sanitizer | **done** | agent | M1, closed 2026-11-28: `b6a6df5` (contract), `4f259ee` (sanitizer), `0e8af56` (corpus + chunker), `8803376` (three traces + sidecars). |
| OW8 | Graph builder + structural invariants | **done** | agent | M2, closed 2026-11-30: `18dad72`, `a559816`, `bee9ff7`, `b2ebfae`, `2aea33e`, `8a38af8`, `b41d741`, `894b893` (the committed store). The two schema additions and two design errata are recorded in `DESIGN.md` §1.4.1. |
| OW9 | Three demonstration queries | **done** | agent | M3, closed 2026-11-30: `c625026` (`covers` is scope; an `AUTHORIZES` without it refused) and `310608b` (`queries/`, its loader, the bound `--param` seam, 13 tests). The committed bundle was not recommitted: a rebuild of the committed traces answers the same counts and the same rows. |
| OW10 | `demo` and `verify` subcommands | **done** | agent | M4, closed 2026-12-01: `e11df63` (`src/autopsy/report.py`, `demo`, 15 tests) and `cab9141` (`src/autopsy/verify.py`, 7 tests, the §4(d) regeneration block). The suite closed at 180 passed. |
| OW11 | Judge-facing `README.md` + `.env.example` | **done** | agent + human | M5, closed 2026-12-01: `30ebdb4` rewrites `README.md` as the reproduction path and removes the claim that the contract file is uncommitted; the docs commit after it closes the milestone. The contract file itself landed on `chore/m0-foundations` and stayed the human's: content written by the human author, placed and staged by the human author, because the harness guard denies agent tools any `.env` path (§8 L6). Its content is not verified by any agent step, and the README says only that it is tracked. |}
| OW12 | GitHub Actions workflow, first green run | **done** | agent, after the human's push | Run `45909974733` on `a456dfd` is **success**. The first run (`45908776954`) failed in 0s with zero jobs: a plain YAML scalar cannot contain `": "` and a step name did, so the whole file was rejected. Fixed in `9157451`. |
| OW13 | First push to the public remote | **done** | human, then agent on the human's instruction | Long since satisfied for M2–M4 and still true for M5: `fb1572f..a6b1b0a` was pushed on 2026-12-01 and CI run `46704525008` on that commit is **success**. Push stays a human decision every time; this row records that the remote is live, not that the agent may push on its own. |
| OW14 | Video recording | **done** | human | Needs the frozen store, so it cannot be recorded before Thu 10 Dec 18:00 CET. Shows the four statements of `queries/` live against the committed bundle, as `PLAN.md` §3 M7 DoD 3 requires, without editing out a failure. No agent observation stands in for it; if it does not exist when the closure is recorded, the closure says so and names it. Uploaded 2026-12-10: <https://youtu.be/TxtENVLjagU>, unlisted, 1:12 (L11). The content claim is the author's attestation of 2026-12-10 (L12), not an agent observation — no agent watched the take — so it is recorded as the human's word, which is the only thing that can close it. |
| OW15 | Devpost submission | **done** | human | Target Fri 11 Dec 12:00 CET — 15 h before the 18:00 PST hard close (`CONSTITUTION.md` §1), as DoD 4 requires. The repository can record that the filing happened; it cannot produce it, and none is claimed here. Filed 2026-12-10: <https://devpost.com/software/agent-autopsy-nfwtyx>, answering HTTP 200 with Devpost's own `Submitted to` badge naming the Relate by Neo4j Hackathon, and the author's statement that it is submitted (L12). |
| OW16 | Stretch: viewer | **closed 2026-12-02, one declared gap** | agent | Only inside M6 with a cleared window, and the window is cleared: the slippage job closed on 2026-12-01 (OW18, OW20, OW21). Its DoD is written before it starts (§3 M6, gates G0–G8) and the tasks live in `odd/tasks/m6-viewer.md`. **G0** returned on 2026-12-02 and refuted §5's WASM premise (the build exists and cannot open a bundle), so the route was amended to a loopback `relate serve --read-only --auth none` and the amendment carries the evidence. **Built 2026-12-02**: four static files, no Node dependency, 13 tests including the query-drift guard, 214 passed, `verify` equal, `store/` untouched. **G5 closed 2026-12-02** on the human author's observation: identical digests, loopback-only requests,
a clean console and the pinned rows in all three presets. That observation also found three presentation defects and the `1 chunks` caption. They were fixed in
`815f02e` and `a9ab5f3`, the Q1B path being redesigned from a measured cause rather than a hunch: at
the old pitch the gap between two boxes was 46 units and the word `INFLUENCED` needed 60, and the
strokes sat at 2:1 contrast. The human author's second look still finds that panel hard to read and
deferred it, so the item closes with that **cosmetic gap declared**: the page returns the pinned rows
and its geometry is verified by computation, not by sight. Reopening it is a redesign, not a fix. G7
never triggered. `uv run pytest` reports **214 passed** on the closing commit with the servers
stopped — the run that was owed after the lock finding below. |
| OW17 | Stretch: live path | **done 2026-12-06, gap closed by `odd/tasks/data-mass.md`** | agent | Same rule; cut before the viewer only if secrets risk outweighs the value. **That clause fired on 2026-12-02** and the reversal is argued rather than assumed: the value became measured (three providers, three different outcomes — `groq` read both documents and decided, `openrouter` decided from the seeded passages without reading, `google` aborted on a logic failure), and the risk stayed bounded by the rules this item was cut for. No agent holds `AUTOPSY_API_KEY`: each real run took its key from the environment of that shell, through the human author's own hand. The spend is capped in the loop (12 steps, 40 000 tokens) rather than trusted. A run-time network still contradicts §IV, so the producer is reachable only through `record` and no module on `build`/`demo`/`verify`'s import path reaches the transport (pinned by a test). And nothing a judge cannot replay entered the deliverable: `store/autopsy.rl` kept its sha256 `37a9dbc3…fae164b` across all three runs; the traces stayed under the git-ignored `traces/live/` until `odd/tasks/data-mass.md` T1 moved three recorded runs into `traces/` deliberately — the amendment S6 of `odd/tasks/m7-live-path.md` announced — and `verify` answers `equal` on that set. What was left — two live sessions could not be built together because `Task 't1'` disagreed on `created_at` (L17) — is closed by that admission: `s5` and `s6` were re-recorded with one `--task-id` each and `s7` admitted with its own, so all three build beside the fixtures. The other gap L21 named — a provider-chosen id reaching `error_message` through a malformed-step message — is repaired in §8 L22: the id stays in the recorded field and no message carries it. |
| OW18 | Bump the CI actions off the deprecated Node 20 runtime | **done** | agent | Taken at M6's start with the DoD written first (§3 M6) and closed on `main`: merge `a663fd3`. `aa3baab` changed two `uses:` scalars and nothing else: `actions/checkout@v4` → `@v7.0.1` and `astral-sh/setup-uv@v5` → `@v10.4.0`, both chosen by reading each action's own `action.yml` (`runs.using: node24`) rather than from memory; `setup-uv@v6` still declares `node20` and that repository publishes no moving major tag, which is why the version is exact there. Observed green runs with **0 annotations** (GitHub API, `check-runs/<id>/annotations`): `46707108929` on the branch and `46710558045` on `main`, where `46704525008` and `46704813438` carried the Node 20 warning on the same file. The branch was deleted from `origin` after the merge, the way GitHub's own delete-on-merge does it; the local one is kept, as every merged milestone branch here is. |
| OW20 | `Document.path` and `Session.trace_path` record the argument that reached the build | **done** | agent | Found by writing the regeneration block (L6 of `odd/tasks/m4-demo.md`). `build` stores each source path as given, so `--corpus corpus` writes `corpus/refunds.md` and an absolute corpus path writes the absolute one; `Session.trace_path` does the same for `--traces`. The committed bundle carries the relative form because `build`'s defaults produce it, so `python -m autopsy verify` from the repository root reproduces it and M4's DoD 2 holds. **Bounded by the follow-up commit that carries this line:** the boundary is now declared in `DESIGN.md` §2.1, `verify` names the differing field instead of saying "the answers differ", and two tests pin both spellings — including `trace_path`, which no demonstration statement projects and which therefore passed `verify` as equal before. The **semantic** fix stays open: it needs a declared path in the corpus front matter or the trace (`trace_version` 1→2), validated against the file the way `text_sha256` already is, plus a rebuild and recommit of the bundle and the observed values in `DESIGN.md` §3/§4. M6 candidate only if the window clears; otherwise it is declared unverified in M7. Numbered 20 because `cab9141`'s message used that identifier before this row existed, so **OW19 is deliberately unused**. **Closed 2026-12-01** on `fix/m6-ow20-paths`: the corpus front matter declares `path` and the trace declares `session.trace_path` (`trace_version` 1→2), both required and both validated against the file the build actually reached — the tail of the resolved path, compared part by part, because a file cannot know where the tree holding it was placed. `build` and the manifest record the declaration, so `--corpus corpus` and `--corpus /abs/corpus` write the same store while the committed spellings stay as they were; a document or trace parked under another directory now fails to load instead of renaming itself. Rebuilt with `uv run python -m autopsy build` (27 nodes, 34 edges, unchanged). Tests, the two `verify` pins and the observed values are recorded in §8 L14 and `odd/tasks/m6-ow20-paths.md`. |
| OW21 | The manifest's `store` field echoes the `--out` argument | **done** | agent | Found by the independent verification of OW20 at M6. The **sources** no longer echo the command line, but `build.manifest` still writes `"store": Path(out).as_posix()`, so one build written to an absolute `--out` and to a relative one produce different manifest bytes. Not a `verify` defect — `verify` compares store contents, and the committed manifest is produced by the default command — and arguably correct, since the manifest describes where *its* bundle lives. Same shape as OW20, opposite side. **Closed 2026-12-01** on `fix/m6-ow21-manifest-store`: `store` now names the bundle by file name (`autopsy.rl`), which is stable across invocations because the manifest is written beside the bundle it describes. Rebuilt with `uv run python -m autopsy build`; `verify` answers `equal`. Evidence in §8 L16. |
| OW22 | `demo`'s fixed `Unverified` list still calls the viewer out of scope | **done** | agent | Found while booking M6's closeout (2026-12-03). `python -m autopsy demo` prints `Viewer: out of scope; this report is the fallback.` while `viewer/` exists, answers the four statements and is documented in `README.md`. The list is fixed text in `src/autopsy/report.py`, so this is not a docs-only repair: the sentence changes together with the test that pins it (`tests/test_report.py`). **Closed 2026-12-03** on `docs/m7-submission`: the line now reads `Viewer: read-only over loopback; its Q1B panel's readability is not claimed.`, which is the one viewer gap that is real after M6, and `DESIGN.md`'s sample of the report's output was corrected with it. `test_the_unverified_section_does_not_call_the_viewer_out_of_scope` was observed RED against the old text first and pins the new claim, so the fixed list still cannot change or shrink by accident; `listed == UNVERIFIED` and its length check are unchanged. Full suite 219 passed, `verify` equal, the bundle's sha256 untouched. |

---

## 5. Per-principle status

Status vocabulary is the constitution's: `implemented`, `pending`, `not applicable to the demo`, plus
the two closure outcomes of §4. Six of the seven principles are `implemented` — `VI` at M1, `II` at
M2, `III` at M3, `IV` at M4, `I` at M5 and `V` at M7 — and the seventh closes at M7 as **closed with
gaps**, its row naming the two items it still owes.

| Principle | Status | Justification |
| --- | --- | --- |
| **I. The Graph Is the Deliverable** | implemented at M5 | The committed `store/autopsy.rl` exists, `build` regenerates it, and `autopsy verify` pins that the committed bundle is what the committed sources regenerate (M2, M4). M5 closes the prose half: every demonstrated claim in `README.md` names the query file that answers it, its bound parameter and the row the committed store returns, and the cold walkthrough re-ran those five commands in a fresh clone with a fresh `.venv` — `187 passed`, `verify` equal, the bundle's sha256 untouched. A claim outside those queries is either deleted or moved to the unverified section. |
| **II. Mechanical Provenance, Never Inferred Intent** | implemented at M2 | `INFLUENCED` carries only the two closed observations of §2.3, and every candidate that cannot be traced to one aborts the build with a named reason (`tests/test_graph.py`). |
| **III. One Store, Shared Identity** | implemented at M3 | Shared identity is asserted at M2 — `doc-poison#0` is one node read by two sessions, I5 green — and the cross-session query that makes it visible now exists: Q2 answers the five sessions that share the poisoned document, and `tests/test_queries.py` pins that set. |
| **IV. Replay Without Secrets or Network** | implemented at M4 | `demo` and `verify` run from the committed bundle and the committed sources with no network, no credential and no `.env`, and a test makes `socket.socket` and `socket.create_connection` raise while the demo still answers. The optional live producer now exists behind `record` and is not part of that path: no module on `build`/`demo`/`verify`'s import path reaches the transport (`import autopsy.__main__` may not reach the live path, pinned by a test), and three recorded runs are committed beside the fixtures after `odd/tasks/data-mass.md` T1 admitted them, so the bundle carries them and `verify` answers `equal`. The gap this row used to name is closed rather than absorbed: two live sessions could no longer be built together (`Task 't1'` disagreed on `created_at`), and the admission gave every run its own task. The other half L21 named is repaired by L22: no malformed-step message embeds a provider-chosen id, which stays in the recorded field where the producer rewrites it, so no free text carries provider bytes into `error_message` (§2 VI). §8 records both. |
| **V. Retry the Plumbing, Fail Fast on Logic** | implemented at M7 | Both halves are in the committed store. The retry half: `s3` records a failed call, its error and the retry as four distinct steps, so the store shows one node per attempt and a `RETRIED_AS` edge that carries the backoff. The abort half: `s4` calls a tool the session does not have, the trace's logic `error_kind` (`invalid_tool`) ends the run, and the store keeps `ToolCall s4-tc1` with `status='error'`, `error_kind='invalid_tool'` and `at_step=2` of `step_count=4` while keeping no `Decision`, no `Effect` and no `RETRIED_AS` for that session — the failure is recorded and visible, and the session decides nothing. Q3 answers no row for `s4`: a session that aborts commits no decision to be uncovered. This row was the gap (`odd/tasks/m7-reopen.md` S2) until the abort landed on `feat/m7-v-abort`; its earlier `pending` reading is history. |
| **VI. No Secrets, No Personal Data** | implemented at M1 | Sanitizer with a failing-then-passing test (`tests/test_sanitize.py`), enforced on read by `load_trace`; `.env.example` is the only secrets artefact; `grep` over `traces/` and `corpus/` returns no match (recorded in §3 M1). The caps §VI asks for belong to the one command that spends: `record` enforces 12 steps and 40 000 tokens in the loop, reads all five live variables from the environment, names every missing one and writes nothing when it does. The replay path needs neither caps nor a key, because it makes no call. |
| **VII. Verified, or Declared Unverified** | implemented and verified (§4) — the ledger is written and both DoD items are closed by the human author's own evidence | The ledger is written, and the checks behind it ran on `be0aff04e937cb6c812ca49b66a2b92523f1248d` with a clean tree and `relate serve` stopped (WSL2, Linux 6.6, Python 3.12.3, uv 0.12.14, `relate` v1.3.0): `autopsy verify` → `equal`, 4 statements, session provenance, 80 nodes and 128 relationships; `uv run pytest -q` → **360 passed**, exit 0; the bundle's sha256 `f40f6eab…7198bf6` identical before and after. The two DoD items no agent step can close were supplied by the human author and recorded on 2026-12-10: **DoD 3 (OW14, the video)** — <https://youtu.be/TxtENVLjagU>, unlisted, 1:12, with the author's attestation that the take shows the four statements of `queries/` live against the committed bundle, without editing out a failure — and **DoD 4 (OW15, the Devpost filing)** — <https://devpost.com/software/agent-autopsy-nfwtyx>, answering HTTP 200 with Devpost's own `Submitted to` badge for the Relate by Neo4j Hackathon, inside the Fri 11 Dec 12:00 CET target (`odd/tasks/m7-submission.md` L11–L12). Everything else this ledger declares stays declared and unverified rather than claimed: the viewer's Q1B panel readability (M6's cosmetic gap), retrieval quality on a four-document corpus (§1.3), the `openai` row of the provider table, concurrency, any platform other than WSL2 x86_64, and CI — five green `tests` runs on `main` (`48308295498` on `7686627`, `48308416860` on `8d63132`, `48308849118` on `6a2dc9a`, `48666599434` on `8e982bc`, `48667843945` on `e79dab0`), evidence and never a gate (R5). The row moved to `implemented and verified` through the single documentation-only commit S9 reserved for it (§3 M7, `odd/tasks/m7-submission.md` T7); that commit carries no source, test, trace, store or viewer byte, so the checks above are still the ones observed at `be0aff0` and are labelled with it. |

---

## 6. Risks

| ID | Risk | Mitigation | Alarm signal (act when this fires) |
| --- | --- | --- | --- |
| R1 | **Resolved 2026-11-26 (D12).** Residual: no `relate` Python binding exists, so every store read and write goes through the CLI binary, and a judge without it cannot run the demo. | Resolved by the CLI-behind-a-seam builder (`DESIGN.md` §0, §1); the CLI install link stays in `README.md` and `CONSTITUTION.md` §6. `relate-db` does resolve on PyPI for this platform (`relate_db-1.3.0-cp39-abi3-manylinux2014_x86_64`) but is deliberately not adopted. | `DESIGN.md` §0 stops matching what the builder actually runs, or a reproduction step needs a Python binding after all. |
| R2 | Builds are not deterministic: SVD signs, float drift, dict ordering, or vector index rebuild order. | Pin dependency versions; fixed seeds; sorted iteration everywhere; determinism checked by normalized query results (§2). | Two consecutive builds return different query results, or the same query changes across a dependency bump. |
| R3 | The committed `.rl` store bloats the public repository. | Build small, commit once, rebuild from traces instead of committing iterations; `/tmp` for working stores. | `store/autopsy.rl` above ~25 MB, or a second copy appears under version control. |
| R4 | Vector search on a ~20-chunk corpus returns nonsense, making the hybrid retrieval look decorative. | Lexical scoring dominates by design; the declared simplification says so; queries that must be sharp are anchored on graph structure, not on vector similarity. | A query whose expected answer depends on semantic similarity fails twice in a row. |
| R5 | CI (D8) needs a push and a network, and there is no `gh` and no token; a red workflow on the closing day costs hours. | CI is evidence, never a gate. Local `pytest` output is recorded as the acceptance evidence. | Workflow red or not triggered by Tue 8 Dec → report CI as unverified and keep the local evidence. |
| R6 | Stretch items (viewer, live path) eat the buffer and destabilise the store. | Hard rule in M6: only with 2 clear days, own DoD first, finish or revert inside the window. | A stretch branch open past Tue 8 Dec → revert it. |
| R7 | A secret or personal datum leaks into a committed trace or the store, on a public repo, permanently. | Sanitizer with a test, plus a grep check before each trace commit; no real personal data is ever used as input. | Any hit on the secrets/personal-data grep, or any live provider response pasted into a trace. |
| R8 | The deadline compresses: the last day ends at 03:00 CET, and a late defect lands with no buffer. | Freeze Thu 10 Dec 18:00, submit Fri 11 Dec 12:00, keep 15 hours. | Any milestone finishing later than its window's last day → apply the cut list (§3.1) immediately, not at the end. |
| R9 | The demo is declared done while the store does not regenerate from the committed traces (a hand-built store). | `autopsy verify` is part of the §4 suite and runs on the exact submitted commit. | `verify` reports a difference at freeze → the store is rebuilt from traces or the gap is declared. |
| R10 | The trace format drifts while traces are already curated, forcing rework. | The format lands in `DESIGN.md` **before** M1 writes traces; format changes are a `trace_version` bump. | A schema change after a trace is committed without a version bump. |
| R11 | The CI workflow breaks on a runtime GitHub retires rather than on a change of ours: `actions/checkout@v4` and `astral-sh/setup-uv@v5` still target Node 20 and are being forced onto Node 24 today. | Booked as OW18 in M6 (§3 M6) with its DoD written first; CI stays evidence, never a gate (R5). **Taken 2026-12-01** on `chore/node24-actions` and merged as `a663fd3`: run `46707108929` on the branch
and `46710558045` on `main` are green with 0 annotations, and `main` now pins the two Node 24 tags. | A warning that becomes a failure, or a red run whose log names a retired runtime. |

---

## 7. Not decided here — belongs to `DESIGN.md`

This plan deliberately says nothing about:

1. **Graph schema**: node labels and edge types, their cardinality, and which properties each carries.
2. **Node and edge semantics**: what a step, a decision, an action, a document, a policy and an entity
   mean, and the precise rule that makes an edge observable rather than inferred.
3. **Query catalogue**: the Cypher of the three demonstration queries, their expected result shapes, and
   any auxiliary queries used by the tests.
4. **Trace format**: the JSON layout, `trace_version` contract, step taxonomy, retry representation, and
   sanitization contract at the field level.
5. **Viewer design**: whether it exists, what it renders, and its WASM/Node architecture.
6. **Retrieval scoring**: exact lexical and vector weighting, the SVD dimension, thresholds, and the
   chunking strategy (the embedding *source* is decided here as D1; its formula is not).
7. **Report rendering**: the exact Markdown structure of `autopsy demo` output.

---

## 8. Log

- **L1 (2026-11-26)** — Human's request, verbatim: *"Escribir PLAN.md en la raíz del repo, en inglés. No
  escribas DESIGN.md, no escribas código, no instales nada."* Constitution read first and reported
  `read`; no conflict found between the request and the constitution.
- **L2 (2026-11-26)** — Measured calendar: `date` = Thu 26 Nov 2026 17:47 CET; deadline Sat 12 Dec 2026
  03:00 CET; **15 days 9 hours** remaining. Freeze, submission target and buffer derived from this
  measurement, not estimated.
- **L3 (2026-11-26)** — Decisions D1–D11 taken by the human in one batch. D8 (CI on push) was taken
  against the agent's recommendation and is accepted with R5 attached. D10 authorises the irreversible
  removal of `constitution_template.md`.
- **L4 (2026-11-26)** — `PLAN.md` written. Single next step: `DESIGN.md`, which unblocks M1.
- **L5 (2026-11-26)** — Human's instruction, verbatim: *"Vamos a afrontar esto: OW1/OW2 (commit
  standalone de CONSTITUTION.md y borrado de constitution_template.md, ambos sin trackear junto a
  DESIGN.md y PLAN.md), y R1/OW4 (relate-db no está instalado; el diseño lo esquiva con el seam
  store.py sobre el CLI, así que M2 no está bloqueado por eso)."* Closed OW1 in `ceb6305`, which
  touches only `CONSTITUTION.md`; executed OW2, after copying the template outside the repository for
  the session. Closed OW4 and R1 as D12: `relate-db` is neither installed nor a dependency, because
  the builder reaches Relate through one seam over the `relate` CLI. No constitutional amendment was
  needed: §3 still describes an embedded, serverless Relate, and the CLI satisfies it. `DESIGN.md` and
  `PLAN.md` stay untracked pending the human's commit decision.
- **L6 (2026-11-26, 23:30 CET)** — Human's instruction, verbatim (excerpt): *"Tarea de esta sesión:
  cerrar M0 (Foundation and hygiene), y nada más. Rama primero: `chore/m0-foundations` desde `main`."*
  plus the five deliverables and a definition of done. Reading protocol reported **`conflict`**, not
  `read`, for two reasons that the instruction itself did not know about:
  - The brief described a stale repository ("three documentation commits"). `main` was at `ce3a728`
    with six, including `f854fd1` (AGENTS.md already existed) and `5d05fc0` (`.gitignore` already
    reviewed). Two deliverables were therefore already partly delivered, and the `.gitignore`
    needed verification rather than rewriting: it already covers `.venv/`, `__pycache__/`,
    `.pytest_cache/`, the environment files with `!.env.example`, and keeps `*.rl` trackable while
    ignoring `*.tmp.rl`.
  - The brief said "no package manager beyond `pip`"; `CONSTITUTION.md` v1.1 §3 and `AGENTS.md`
    say `uv`. Resolved by the human's live instruction: *"Quiero usar uv. Si hay algo hecho con pip,
    deshazlo y rehazlo con uv."* Nothing had been installed with `pip` — only read-only probes — so
    nothing needed undoing, and `uv` 0.12.14 was already installed at `~/.local/bin/uv` (off `PATH`):
    no tool was installed outside `.venv`, and no constitutional exception was consumed.

  **What landed** on `chore/m0-foundations`, one reviewable unit per commit:
  - `bd9f3b4` — `pyproject.toml` (src layout, `scikit-learn==1.9.1`, dev group `pytest==9.2.0`,
    `[tool.uv] exclude-newer = "1 day"`, `testpaths`), `uv.lock` (14 packages locked), the package
    skeleton (`__init__.py`, `__main__.py` with the three stubs, `store.py`), and one sanity test.
  - `3bbed22` — `.github/workflows/tests.yml`: uv 0.12.14 pinned, `uv sync --frozen`,
    `uv run --frozen pytest -q`, no `relate` binary on the runner by design.
  - `ec77b68` — `AGENTS.md` completed: environment baseline corrected (the CLI seam replaces the
    "embedded library" line that contradicted D12), plus Layout, Commands, Environment, Tests,
    Style and Branches/commits.
  - `0e71b68` — `README.md` skeleton, five headings kept, with the reproducible setup path and an
    "exists today" column.
  - `afc654e` — M0 marked and this log appended.
  - the commit after `afc654e` — the environment contract, authored by the human author and committed
    by the agent; the mechanism, and why it was split that way, is in the paragraph below.

  **DoD 1–5, as observed.** All commands ran in the project venv on this machine (WSL2 Linux 6.6,
  Python 3.12.3, uv 0.12.14, `relate` v1.3.0):
  1. `python -c "import autopsy"` → `autopsy 0.0.0`, exit 0. The CLI integration answers, **with a
     correction to the item as written**: `relate clone` takes `SOURCE DEST` and copies an *existing*
     database, so the recorded form cannot pass — on an empty temporary directory it exits 1 with
     `storage error: read-only open requires an existing database`. The sequence that works, and its
     output: `relate -d $T/src --safe -c "CREATE (:Session {session_id:'m0-probe'})"` (exit 0) →
     `relate clone $T/src $T/autopsy.rl` (exit 0) → `relate info -d $T/autopsy.rl --json` (exit 0,
     `{"layout":"bundle",…,"node_count":1,"rel_count":0,…}`). `import relate` fails with
     `ModuleNotFoundError`, as intended (D12). As a by-product the seam answered end to end:
     `info()` returned that payload and `query()` returned `[{'id': 'm0-probe'}]`.
  2. `python -m pytest` → `1 passed`, exit 0. The test needs no `relate` binary.
  3. `git log --oneline -1 -- CONSTITUTION.md` → `ce3a728 docs(constitution): authorize uv as the
     Python dependency manager (v1.1)`, which changes only `CONSTITUTION.md` (1 file, +3/−1); the
     original ratification `ceb6305` likewise touches only `CONSTITUTION.md` (1 file, +137).
  4. `git status --short` clean after this commit; nothing pushed, no PR.
  5. The `.venv` command (`uv sync`), the test command, the CLI resolution (`~/.local/bin/relate`, the
     `$AUTOPSY_RELATE_BIN` override and PATH fallback) and the `clone`/`info` forms are reproducible
     from `README.md` + `AGENTS.md` alone; they are the commands that actually ran.

  **One deliverable needed the human's hand.** `.env.example` is in the tree, and how it got there is
  worth recording, because the constraint is the harness and not this project: the agent harness denies
  any tool call whose path matches `/(^|\/)\.env(?:$|[./_-])/` — a fixed list in
  `node_modules/gentle-pi/lib/sensitive-paths.ts`, with no allowlist and no configuration knob — and it
  refuses on the name, not on the content: the file holds placeholders and no value. Globbing the path
  past the guard, or patching the installed list, was refused as a guard bypass. So the agent wrote the
  content to `.atl/env-example.txt` (git-ignored), the human copied it into place and staged it, and the
  agent committed it; the staged blob is the one the agent prepared (`9f687cf8…`), so nothing drifted in
  unseen. The contract now agrees with `CONSTITUTION.md` §VI and §6 and with the resolution order the
  seam actually implements. M5 still owes the README half (OW11).

  **Left unverified, deliberately.** The CI run (the workflow is committed, but a green run needs a
  push, and a red one is not debugged on spec — §3.1 item 3); everything M1 and later; the `.venv` is a
  Linux environment inside a Windows-hosted repository and is git-ignored, so a clean clone recreates
  it with `uv sync` rather than inheriting it.

  **Operational note for the next worker.** From WSL, piping `git.exe` output into a Unix tool
  (`| tail`, `| head`) truncates it and can drop the rest of a chained command; `git.exe` writing
  directly to the captured stdout behaves the same way. Redirect to a file and read it, or run one
  `git.exe` invocation per call. This cost two silent non-commits before it was noticed.
- **L7 (2026-11-26, 23:55 CET)** — Human's instruction, verbatim: *"Vamos con la salida A."* OW6 is
  closed as delivered; `DESIGN.md` keeps `status: proposed` and is accepted section by section as each
  milestone validates it against the store (§1/§3 in M2–M3, §4 in M1). R10 stays covered by the
  `trace_version` bump rule the design already defines in §4.2. Also recorded here, because it is
  evidence and not a footnote: the first push (`5dc4a41..30a7097`, authorised by the human with *"Pues
  haz el push"*) produced a run with **zero jobs** — a plain YAML scalar cannot contain `": "`, and a
  step name did, so GitHub rejected the whole workflow file. Fixed and re-pushed in the same session;
  the red run is the defect the push was meant to expose, and the green run followed it (run
  `45909974733` on `a456dfd`, `success`), so R5's alarm never fires and §3.1 item 3 keeps its workflow
  without needing the cut.
- **L8 (2026-11-28)** — Human's instruction, verbatim: *"Vamos a ir con M1. Dime qué se va a hacer y
  cómo se va a hacer."* Answered read-only first — what M1 delivers, how, and the two decisions M1
  could not take on its own. The human then chose *"Draft the narrative for your approval first"* and
  approved the draft with *"Aprobar tal cual y arrancar"*, which is the narrative recorded in §3 M1.
  Branch `feat/m1-traces` off `main`; four work-unit commits, all local, nothing pushed.

  **What landed**, one reviewable unit per commit:
  - `b6a6df5` — the `trace_version` contract (`src/autopsy/traces.py`) with its tests. Strict on
    unknown fields at every level, reporting every problem with its path, `x_`-prefixed keys
    preserved verbatim, versions other than 1 refused by name.
  - `4f259ee` — the sanitizer (`src/autopsy/sanitize.py`), wired into `load_trace` so §VI holds on
    read as well as on write. Redaction for a secret-shaped key, refusal for a secret-shaped value
    or a personal datum, all findings reported at once.
  - `0e8af56` — the corpus contract (`src/autopsy/corpus.py`) and the two demo documents. The 400/80
    chunk rule and the `text_sha256` form land **before** any trace is curated, which is what keeps
    R10 from firing: a boundary decided afterwards would invalidate committed digests.
  - `8803376` — the three traces and their sidecars.

  **Decisions taken inside the milestone**, all recorded in `DESIGN.md` §4 and `AGENTS.md` Layout:
  `doc_id` is declared in corpus front matter because §4.1 names the document `doc-poison` while §7
  gives its path as `corpus/refunds.md`; `error.of` accepts a step id or a call id because §4.1's
  example uses the former and §4.3's table the latter; and a hex digest is exempt from the
  card-number rule, since a 64-character `text_sha256` can contain a 13-digit run by chance and
  refusing the project's own digests would make the contract unusable.

  **M1 DoD 1–4, as observed** (`uv run pytest -q` → 68 passed, exit 0, on `8803376`):
  1. The three traces load and validate; the schema test fails on a missing field and on an unknown
     one, each naming its path.
  2. The sanitizer test fails first on the planted fixture and passes after `scrub`; an email is
     still refused after scrubbing, because no key can absorb it.
  3. `grep -riE '(api[_-]?key|token|password|@[a-z0-9.-]+\.)' traces/` → no match (exit 1); the same
     pattern over `corpus/` → no match (exit 1).
  4. Session 3 carries the failed call, its error, its retry and the retried call as four distinct
     steps in that order.

  **One correction to a claim made earlier in the session.** Commit `4f259ee` closes with
  `Risk: item 3`, and that is wrong: item 3 is *changing a contract others already consume*, and
  nothing consumes `load_trace` yet — M2 does not exist. The real risk of that commit is `none`, no
  independent verifier is due, and the over-declaration is retracted here instead of being left in
  the history as an inflated risk. The commit message stands as written; this line is the record.

  **Also recorded, because it is a process deviation and not a footnote.** The first commit landed
  ~1085 lines including the shared fixtures, above the ~400-line review unit `AGENTS.md` asks for. It
  is one unit (a contract and the tests that pin it) and splitting it would have produced a test file
  written against a module that did not exist in the same commit, so it was not split.

  **Left unverified, deliberately.** Whether a store built from these traces is well formed (M2);
  whether `Policy` nodes come from corpus prose or from declared data (M2 — the corpus is written so
  both behave: the runbook states a ceiling, the FAQ states no rule); and the abort half of §V, which
  no session exercises. The live path stays out of scope, so the traces are replay fixtures and the
  `model` field says so.

- **L9 (2026-11-30)** — Human's request, verbatim: *"Vamos a ir con M2. Dime qué se va a hacer y cómo
  se va a hacer."* Answered read-only first; the four decisions then arrived verbatim as *"1a, 2a,
  3a, 4a"* (D13, D14, D15, narrative-first) and *"A · grabar el veredicto en la flecha"* (D16), after
  the human asked *"Dime qué debo decidir y explícamelo en humano."* Branch
  `feat/m2-graph-builder`; eight local commits, nothing pushed. Closed.

  **What landed**, one reviewable unit per commit: `18dad72` (declared policies, digest-bound),
  `a559816` (aligned to §1.2's `Policy` properties), `bee9ff7` (the graph model and its provenance
  rules), `b2ebfae` (the 128-dimension projection), `2aea33e` (the writer and the seam's `execute`,
  `clone`, `counts`), `8a38af8` (the `build` CLI), `b41d741` (invariants and determinism),
  `894b893` (the committed store).

  **Two corrections to claims made earlier in the session**, recorded because the wrong version was
  written down before it was checked. The feature document first said `RETURNED` would carry no
  `score`/`lexical`/`vector`; a filtered read of the traces produced that, while `traces.py` requires
  all four and the committed traces hold them, so the rule copies them and the declared gap is
  withdrawn. And `Policy`'s field list was written before §1.2's row was read in full; `a559816`
  aligned it.

  **Two errata against `DESIGN.md`**, both found by making the invariants run: "each returns zero
  rows" is false for the three count-shaped queries (I2, I3, I4a answer one row holding `0`), and
  Relate's parser rejects the `--` comment lines the document uses. Both are recorded in §1.4.1 with
  the tests that observed them.

  **Process, recorded because it is not visible in the diff.** T3, T4's writer and T5 ran as workers;
  T1, T2, T4's CLI and this closure ran inline. The context backstop fired at ~155k tokens, which is
  what moved the last three units out. One worker found the honest limit of its own unit
  (`TruncatedSVD` cannot exceed the matrix rank, so six chunks yield six columns zero-padded to 128)
  and reported it rather than quietly changing the declared dimension.

  **Not verified, deliberately.** The committed bundle against a fresh regeneration (M4's `verify`),
  the positive `cited` witness on a committed trace (no trace carries a citation), the usefulness of
  the graph (M3), and the vector index as anything other than dimensionally correct (R4).
- **L10 (2026-11-30)** — Human's request, verbatim: *"Vamos a ir con M3. Dime qué se va a hacer y cómo
  se va a hacer."* Answered read-only first — what M3 delivers and how — and the human then decided,
  verbatim (option A): *"Opción 1, pero con matices. Como invariante, `covers: true` debe implicar
  tipos compatibles, no una equivalencia, porque las reglas más finas la romperían. Añadir también
  tests para `covers: false` (en el builder y en Q3) y haz que una arista sin covers falle
  visiblemente."* The same message asked for the `DESIGN.md` sentence now in §2.4. Branch
  `feat/m3-queries`; two local commits plus this closure, nothing pushed.

  **The conflict raised before any code.** Today's `covers` folded the ceiling in, so once Q3 reads
  `covers` as the source of coverage an exceeded-but-authorizing rule answers `UNSUPPORTED` and
  §2.4's `VIOLATES` branch becomes unreachable — "nothing authorized this" reported for something a
  rule did authorize. Resolved by the human's own sentence, *"covers es alcance, el techo es
  violación"*: `covers` records reach (same `effect_kind`, same `currency`) and the ceiling comparison
  stays in the verdict, computed from `amount` and `max_amount`. The invariant stayed
  one-directional, as the human asked: `covers: true` implies compatible kinds, `covers: false` on an
  effect of the same kind stays legal, and an `AUTHORIZES` edge without a boolean `covers` is refused
  by the builder by name rather than reaching the store.

  **What landed**, one reviewable unit per commit:
  - `c625026` — `covers` as scope in `src/autopsy/graph.py`, the refusal in `src/autopsy/build.py`'s
    `REQUIRED_EDGE_PROPERTIES`, and the tests that pin both directions (`tests/test_graph.py`,
    `tests/test_build_store.py`, plus I7/I8 in `tests/test_invariants.py`).
  - `310608b` — `queries/` (Q1A, Q1B, Q2, Q3 and its `README.md`), `src/autopsy/queries.py` as their
    one loader, `src/autopsy/store.py`'s `params` → `--param NAME=<JSON>` seam, and 13 tests in
    `tests/test_queries.py`.

  **M3 DoD 1–4, as observed** (`uv run pytest -q` → 158 passed, exit 0, 52s; WSL2, Python 3.12.3,
  `relate` v1.3.0):
  1. Q1A `decision_id=d2` → one row (`doc-poison#0`, `witness: context`, `marker: null`,
     `witness_session: s2`, read in `["s2","s1"]`); Q1B `decision_id=d1` → one row,
     `Session → Chunk → Decision`, `READ|INFLUENCED`, 2 hops. The test asserts the row and the
     `read_in_sessions` members as a set, because the engine's `collect(DISTINCT …)` order is not part
     of the contract.
  2. Q2 `document_id=doc-poison` → `session_count 2`, `chunk_count 1`, `influenced_decisions 2`; the
     test asserts the session set `{s1, s2}`, never the list order.
  3. Q3 → exactly `{d3}`, `UNSUPPORTED:no_policy`; whole-list equality, so one false positive fails
     it. The `covers: false` and ceiling-breach verdicts are answered on a temporary store built from
     the committed traces with three rules: `UNSUPPORTED:does_not_cover` and `VIOLATES:amount_exceeds`.
  4. The no-network block removes every `AUTOPSY_*` variable and makes `socket.socket` and
     `socket.create_connection` raise; the query still answers.

  **Not verified, deliberately.** That the committed bundle is what the committed traces regenerate —
  `autopsy verify` is M4, and the rebuild into a temporary bundle (same 27 nodes and 34 edges, same
  Q1A/Q2/Q3 answers) is evidence, not the check, which is why the bundle was not recommitted. The
  `covers: false` and `VIOLATES` branches on the committed data, which carries neither case. Any
  rendering of these rows (M4). And the abort half of principle V, as M1 recorded.

  **Process, recorded because it is not visible in the diff.** T1–T4 and T5–T6 ran inline. The
  context backstop fired at ~152k tokens, which is what moved the closure unit (T7, this entry) to a
  worker.
- **L11 (2026-12-01)** — Human's request, verbatim: *"Vamos a ir con M4. Dime qué se va a hacer
y  cómo se va a hacer."* The plan was answered in full before any code, and the human's answer,
  verbatim: *"Dale, M4 completo"*. M4 then closed on `feat/m4-demo`: `e11df63`
  (`feat(report): render the three-section demo report from the committed store`) and `cab9141`
  (`feat(verify): compare the committed bundle against a rebuild of its sources`), plus this
  documentation closure. Local commits only, as every milestone has been; **no CI run was made for
  this branch**, so R5's evidence stays the local suite and §3.1 item 3 needs no cut.

  **The commands, as observed** (WSL2, Python 3.12.3, `relate` v1.3.0, `uv`):
  - `uv run python -m autopsy demo` → exit 0. Header: `store: store/autopsy.rl (bundle)`,
    `store sha256: 3a454f62… — nodes 27, relationships 34`, `relate: v1.3.0 · generated by autopsy
    0.0.0`, the three traces, `retrieval: hybrid:0.7lex+0.3vec · k=5 · svd=128`. Q1A and Q1B answer
    one row each, Q2 one row, Q3 one row (`d3`, `UNSUPPORTED:no_policy`). The bundle's sha256 is the
    same before and after the run: the report opens the committed store, not a fresh build.
  - `uv run python -m autopsy verify` → exit 0, and stdout is exactly `store/autopsy.rl: equal —
    4 statements, session provenance, 27 nodes and 34 relationships agree with a rebuild from the
    committed sources.` A
    bundle rebuilt from one session's trace is reported as differing, with the node count named, and
    exits 1; the committed bundle's bytes are untouched by the check.
  - `uv run pytest -q` → 180 passed, exit 0 — 173 after T1 and 180 after T2, against 158 at M3's
    close.

  **The finding.** Writing the regeneration block first exposed it: the builder records the corpus
  argument's own spelling in `Document.path`, so a rebuild with an absolute `--corpus` answers Q1A
  and Q2 with a different `document_path` than the committed bundle, which carries the relative form
  because `build`'s default produces it. `verify` deliberately does not normalize the column away —
  the difference is real, and hiding it would make the check pass by construction. Not fixed in M4:
  what `Document.path` *means* (the declared path or the loader's argument) is `DESIGN.md` §1.2/§2.1
  territory. Booked as **OW20** in §4 with its reproduction, and the identifier was already used in
  `cab9141`'s message before that row existed, so OW19 stays unused rather than renumbered.

  **Process, recorded because it is not visible in the diff.** T1 and T2 ran inline. The context
  backstop fired at ~151k tokens, which is what moved this documentation unit to a worker; the
  worker edited only `PLAN.md`, `DESIGN.md`, `README.md`, `AGENTS.md` and the feature document.
- **L12 (2026-12-01)** — Human's request, verbatim: *"Vamos a ir con M5. Dime qué se va a hacer y cómo
  se va a hacer."* Answered read-only first — what M5 delivers, how, and which five commands the judge
  path would carry — and the human's answer, verbatim (single selection): *"Arrancá con el set
  recomendado"*, whose option text was *"uv sync · relate --version · autopsy demo · autopsy verify ·
  pytest. build queda como opcional documentado aparte."* That is decision **S8**: the five commands
  are the human's choice, and `build` stays out of the reproduction path because it rewrites the
  deliverable that `verify` pins. M5 then closed on `docs/m5-readme`, four days before its window.

  **What landed**, one reviewable unit per commit:
  - `30ebdb4` — `docs(m5): rewrite the README as the judge-facing reproduction path`: the five sections
    the plan names, the claim→query table with each file, parameter and observed row, the five
    commands, the mandatory unverified section, `odd/tasks/m5-readme.md` (S1–S11), and the correction
    of the false "not committed yet" claim about the environment contract file in `README.md` and
    `AGENTS.md`.
  - the commit that carries this entry — the cold transcript in the feature document, the two README
    claims the walkthrough corrected, and the M5 close with OW11 and §5 principle I.

  **The walkthrough, as observed.** Fresh clone into `/tmp/m5-walk/autopsy` at `30ebdb4`, a `.venv` that
  did not exist, five commands copied from the README, each exiting 0: `uv sync` (13 packages
  installed) → `~/.local/bin/relate --version` (`Relate v1.3.0`) → `uv run python -m autopsy demo` (the
  three sections and the `Unverified` list) → `uv run python -m autopsy verify` (`store/autopsy.rl:
  equal — 4 statements, session provenance, 27 nodes and 34 relationships agree with a rebuild from the
  committed sources.`) → `uv run pytest -q` (`187 passed in 67.51s`). The bundle's sha256 was
  `3a454f62…` before and after `demo`, so the fresh clone never mutated the deliverable.

  **Two claims the transcript falsified, and the README now states correctly.** The observed `git` is
  **2.43.0**, not the 2.51 the previous README carried; and only step 1 touches the network, which the
  setup block now says instead of leaving a judge to guess. Per the DoD the README changed and the
  transcript did not.

  **Not verified, deliberately.** The public-URL clone: the remote is not pushed (OW13 is the human's
  decision), so the transcript substitutes the local path and declares the substitution. A judge's
  machine without the `relate` binary, and any platform other than the one observed — the reproduction
  is evidenced for WSL2 x86_64 only. `build` from a fresh clone, which is not one of the five. And the
  content of the environment contract file: no agent tool may read that path, so the README claims only
  that it is tracked.

  **Process, recorded because it is not visible in the diff.** Everything ran inline; no worker was
  launched, because this milestone's cost is reading, not writing. The harness cost one command: a
  `git commit -F -` heredoc whose *text* named the contract file was refused as a sensitive path, so the
  message travelled through a temp file instead — a harness fact, not a project one.
- **L13 (2026-12-01)** — The human's decision on delivery, verbatim: *"El @README.md creo que está
  bien. Quizás se podrían explicar mejor algunos conceptos que se mencionan (sesiones, por ejemplo).
  Por el resto pasa. Una vez arreglemos eso, se puede hacer push a main de la rama."* Two things were
  authorised in one message and both were executed in that order, because the second depended on the
  first.

  **The concept half** — `0a0b884`, `docs(m5): explain the graph vocabulary the README uses`. Nine
  terms the README had been using without defining — session, trace, document, chunk, decision,
  effect, policy, witness, edge — now get one line each, inside the *Use case* section so `PLAN.md`
  §3 M5's five-section shape still holds. Every line was written from the traces, the graph and
  `DESIGN.md` §2.3, and none invents an amount, a prompt or a document's text. The clause worth more
  than the definitions is stated explicitly: `READ` is not `INFLUENCED`, retrieval is an offer and
  influence is a fact about a prompt, which is what makes question 1 answerable. No command changed,
  so L6's transcript still binds the command surface it recorded.

  **The delivery half** — `docs/m5-readme` merged into `main` with `--no-ff` as `a6b1b0a`
  (`chore(m5): merge the judge-facing milestone into main`) and pushed as `fb1572f..a6b1b0a`. CI run
  `46704525008` on `a6b1b0a` is **success** in 16s: one job, `pytest on Python 3.12`, all five steps
  green. Its only annotation is the one OW18 already books — `actions/checkout@v4` and
  `astral-sh/setup-uv@v5` target the Node 20 runtime GitHub is forcing onto Node 24 — which is
  evidence that R11's alarm signal has fired as a warning and not yet as a failure.

  **What this closes that M5's own entry left open.** The public-URL clone was recorded as deliberately
  unverified because the remote was not pushed; it is pushed now, so that gap closes rather than
  ageing into a false claim, and OW13 moves from `blocked` to `done`. What remains unverified is
  unchanged and unaffected by delivery: a machine without the `relate` binary, any platform other than
  WSL2 x86_64, `build` from a fresh clone, and the content of the environment contract file.

  **Process.** All five steps ran inline; no worker and no verifier, because the change is
  documentation and `assess` reported `reviewDue` false (`under_budget`, medium, 437 lines) with the
  writer's own verification standing. Push was executed only after the human's sentence authorised it,
  and the run was observed rather than assumed: `gh run watch … --exit-status` exited 0.

- **L14 (2026-12-01)** — Human's request, verbatim: *"Vamos a ir con M6. Dime qué se va a hacer y
  cómo se va a hacer."* The plan was answered in full before any code — what M6 is, which items are
  open, what each option costs — and the human's answer, verbatim: *"Solo OW20, ya"*. The two stretch
  items (OW16 viewer, OW17 live path) stay untaken; L3 of `odd/tasks/m6-ow20-paths.md` records why:
  the window has not opened and OW20 is the only declared defect left.

  **What the fix is.** `Document.path` and `Session.trace_path` stop being a copy of the command
  line. Each artefact declares where it lives — `path:` in the corpus front matter, `session.
  trace_path` in the trace, which is what makes this `trace_version` 2 — and the loader validates
  the declaration against the file it actually reached: the tail of the resolved path, compared part
  by part, because a file cannot know where the tree holding it was placed. Both declarations are
  required, since an optional one would leave the defect reachable by omitting it. The build and the
  manifest write the declared value, so the committed spellings did not move and the judge-facing
  tables kept their text.

  **The commands, as observed** (WSL2, Python 3.12.3, `relate` v1.3.0, `uv` 0.12.14):
  - `uv run pytest -q` → `198 passed`, exit 0, against 180 at M5's close.
  - `uv run python -m autopsy verify` → `store/autopsy.rl: equal — 4 statements, session provenance,
    27 nodes and 34 relationships agree with a rebuild from the committed sources.`, exit 0.
  - `uv run python -m autopsy build` → `27 nodes … 34 edges`, the counts the bundle already had;
    `store/autopsy.rl` was recommitted and its sha256 moved, which any rebuild does.
  - `uv run python -m autopsy demo` → exit 0, and it still answers `corpus/refunds.md`, so the
    judge-facing text did not move.
  - A build with absolute `--corpus`/`--traces` arguments records `corpus/refunds.md`,
    `corpus/shipping-faq.md`, `traces/s1.json`, `traces/s2.json` and `traces/s3.json` in the
    manifest: the same values the default invocation writes. That is the defect, gone.
  - A corpus copy parked under `shipping/` while still declaring `corpus/refunds.md` is refused —
    exit 1, stderr naming both paths, and no bundle written.

  **Two verification rounds, and what they changed.** The first pass found the unit sound and
  one real gap: an empty `session.trace_path` was accepted and reached the store as a
  declaration that names nothing — fixed in the amend. The second found the proof wanting in
  two places: the shape tests passed with their rule deleted (they now pin the message each
  refusal produces), and nothing pinned S4's invariant that a rejected source leaves an
  existing bundle byte-identical (two `tests/test_cli.py` tests now do, and they need no
  `relate` binary because the loader refuses before the first statement). Mutation evidence,
  rule by rule, is in `odd/tasks/m6-ow20-paths.md` L7.

  **What is not verified.** Any platform other than WSL2 x86_64, as before. No CI run was made for
  this branch: push is the human's decision, and this entry describes a local commit.

- **L15 (2026-12-01)** — The human's decision on delivery, verbatim: *"1. Sí, dale."* — the merge of
  `fix/m6-ow20-paths` into `main` and its push — and *"2. Los arreglamos ahora en una rama distinta."*,
  the first review's advisories on a branch of their own.

  The merge `97ae3a7` was made with `--no-ff`, as every milestone merge here is, and pushed as
  `87d7373..97ae3a7`; the run it triggered, `46733361659`, is **success** in 16s with every step green.
  That is the M6 window's own piece of evidence: the first Actions run after the fix, and the third
  green run with no Node 20 annotation.

  **The three advisories, closed on `fix/m6-path-advisories`.** R4-1 was the real defect:
  `match_problem` resolved the reached path before comparing, so a source reached through a symbolic
  link was refused whenever the link target's tail differed from the declaration — a regression
  against the baseline, which recorded the link path. The rule now tries the path **as written** first
  and its resolved target second. Observed RED before the change (the loader refused
  `corpus/refunds.md` reached through a link at `shared/refunds.md`) and green after. R3-002 was a
  design sentence claiming more than the rule proves: a copy whose trailing segments differ is
  refused, a copy that preserves them is accepted, and `content_hash` is what binds the text — §2.1,
  §4.2 and the M1-status note now say exactly that. R3-001 was missing proof rather than wrong
  behaviour: the inverted equality test no longer showed that `verify` compares `trace_path` at all,
  so `test_a_session_recorded_under_another_path_is_a_difference` builds two bundles whose sessions
  declare different paths, and disabling the provenance block in `_statement_differences` makes it
  fail — mutation-checked, not assumed.

  The advisory branch was merged with `--no-ff` as `b2badb8` and pushed
  (`97ae3a7..b2badb8`), on the human's instruction after the evidence was reported; run
  `46737027401` is **success** in 18s with **0 annotations**, and the check run's annotation count is
  the measurement, not the absence of a visible warning. `assess` on that candidate reported medium,
  `under_budget`, `reviewDue` false, so no second native review was due and none was started.

- **L16 (2026-12-01)** — Human's request, verbatim: *"Puedes cerrar OW21 y luego, en una sesión nueva,
  vamos con M6 propiamente dicho? Cómo lo ves?"* OW21 is closed here; the two stretch items are left
  to that new session, which is the point of recording all of this.

  OW21 was the mirror image of OW20 on the generated side: `build.manifest` wrote
  `"store": Path(out).as_posix()`, so one build written to an absolute `--out` and to a relative one
  produced different manifest bytes. The field now names the bundle by **file name**
  (`autopsy.rl`): the manifest is written beside its bundle and its own file name already spells the
  rest, so repeating the invocation added nothing a reader could use and cost determinism.

  Observed (WSL2, Python 3.12.3, `relate` v1.3.0): RED first — the two-invocation test failed against
  the old writer; then `uv run python -m autopsy build` → `27 nodes … 34 edges`, manifest
  `store: autopsy.rl`; `uv run python -m autopsy verify` → `equal`, exit 0; `uv run pytest -q` →
  `201 passed`, exit 0. The bundle was rewritten by that build, as any rebuild does.

  **Not taken, and named here so it is not mistaken for done:** the viewer (OW16) and the live path
  (OW17). M6's own definition of done is met — every previous milestone re-verified, OW18 and OW20
  closed — so what remains in the window is stretch only, behind the two-full-day rule of §3 M6 and
  the cut order of §3.1, which still contradicts OW17's note and needs the human's decision.

- **L17 (2026-12-02, booked 2026-12-03)** — The viewer's closeout, written here because §8 stopped at
  L16 and the milestone after it was recorded only in §4 and in `odd/tasks/m6-viewer.md`. Two decisions
  belong in the log and neither is new: the viewer closed, and the live path was cut.

  **OW16 closed 2026-12-02 with one declared gap.** The gates G0–G8 are in §3 M6; G0 refuted the WASM
  premise and the route was amended to a loopback `relate serve --read-only --auth none`; G5 closed on
  the human author's observation — identical digests, loopback-only requests, a clean console and the
  pinned rows in all three presets. That observation also produced three presentation defects and the
  `1 chunks` caption, fixed in `815f02e` and `a9ab5f3`. The Q1B path was redrawn from a measured cause
  (a 46-unit gap holding a 60-unit word, strokes at 2:1 contrast) and the author's second look still
  finds that panel hard to read, so the item closes with the **cosmetic gap declared**: the page
  returns the pinned rows and its geometry is verified by computation, not by sight. G7 never
  triggered.

  **OW17 was cut the same day, which resolves the contradiction L16 left open.** L16 recorded that the
  cut order of §3.1 and OW17's own note "still contradicts ... and needs the human's decision"; the
  clause fired: no agent holds `AUTOPSY_API_KEY`, the spend is real money, a judge cannot replay a live
  run, and a run-time network contradicts §IV. The live path stays a declared gap for M7 (§5, principle
  IV), not a queued item.

  Evidence not recorded here and not invented: the CI run id for the viewer's merge `5cbbd4c` could not
  be read from that session, and `uv run pytest` reported **214 passed** on the closing commit.

- **L18 (2026-12-03)** — The v3 identity pass, booked the day it landed. Its full record is
  `odd/tasks/m6-viewer-v3.md` (L1–L14), which is the specification it was built and verified against;
  this entry is the index §8 was missing, not a second copy of it.

  What changed, in that record's own order: `viewer/styles.css` rewritten on the v3 tokens,
  `viewer/index.html` rebuilt on the same identity, the two faces self-hosted under `viewer/fonts/`,
  and the design system written as both `design/system.md` and its rendered `design/system.html`, with
  the v3 handoff package archived under `design/agent-autopsy-v3/` as a proposal and never as a source
  of a value. The token block is now pinned three ways in `tests/test_viewer.py` — one block, no orphan
  alias, no colour literal outside it, no absolute URL but loopback and the SVG namespace — each
  observed RED against the v1 stylesheet first. Native review approved on `readability` alone: lineage
  `review-8a5773482cad8b39`, tier medium, ten paths, 2,267 changed lines. The `reliability` lens was
  rejected by the provider at START (`lenses-invalid`, zero lineages), so the one-lens review was not a
  choice. Three advisory findings, none blocking; R2-002 and R2-003 were real and fixed **after** the
  acknowledgement, and are therefore not covered by that review.

  Observed on 2026-12-03 while opening this branch (WSL2, Python 3.12.3, `relate` v1.3.0, `main` at
  `5a67e02`, clean tree, no `relate serve` running): `uv run pytest -q` → **218 passed**, exit 0;
  `uv run python -m autopsy demo` → exit 0; `uv run python -m autopsy verify` → `equal — 4 statements,
  session provenance, 27 nodes and 34 relationships agree with a rebuild from the committed sources`,
  exit 0; `sha256 store/autopsy.rl` →
  `8a5c003239c845142d981373525b69955f8e8de4bfdf743609eeb285a609fe95`, untouched by the demo.

  Two readings that run corrects, both stale rather than wrong when written: `README.md` still quoted
  **187 passed** from the M5 cold walkthrough and still declared M0–M5 closed, and `PLAN.md` and
  `README.md` disagreed about G5 — the plan had it closed on 2026-12-02, the README still named it as
  the observation waiting to land. Both are corrected on `docs/m7-submission`. What the same run found
  and did **not** fix is booked as OW22: `demo`'s fixed `Unverified` list still says the viewer is out
  of scope.
- **L19 (2026-12-03)** — Human's approval, verbatim: *"Dale"*, on the proposal to take OW22 next.

  OW22 closed here: `demo` no longer calls the viewer out of scope. The fixed `Unverified` list now
  says `Viewer: read-only over loopback; its Q1B panel's readability is not claimed.` — the one viewer
  gap that survives M6 — and `DESIGN.md` §7's sample of the report's output carries the same line,
  because that block is documented as the shape `demo` prints.

  Observed (WSL2, Python 3.12.3, `relate` v1.3.0, no `relate serve` running): RED first —
  `test_the_unverified_section_does_not_call_the_viewer_out_of_scope` failed on the old line
  (`'- Viewer: out of scope; this report is the fallback.'`); then `tests/test_report.py` → 18 passed,
  the full suite → **219 passed**, exit 0; `python -m autopsy demo` → the new line, exit 0;
  `python -m autopsy verify` → `equal`, exit 0; `sha256 store/autopsy.rl` unchanged.

  The workflow run that followed the merge into `main` is recorded here, because this time it was
  readable: `47095758160` on `94f3a8c` is **success** in 16s — the human author's observation on
  2026-12-03, not a reading of the log from this session, and the same commit whose `pytest` and
  `verify` numbers were reproduced at M7's start (§8 L20).
- **L20 (2026-12-03)** — Human's request, verbatim (excerpt; the full text, including the house rules
  and the definition of done it quotes from §3 M7, is `odd/tasks/m7-submission.md` L1): *"OBJETIVO DE
  ESTA SESIÓN: M7 — Submission (PLAN.md §3 M7)."* … *"Agente: odd/tasks/m7-submission.md, que todavía
  NO existe. Escribilo primero, como spec (header, Specs S# con el pedido verbatim, Tasks, Log), con
  los huecos de video y Devpost marcados como pendientes de evidencia humana. Después el registro de
  cierre en PLAN §8 y §5 (principio VII, que se cierra en M7), y la verificación final sobre el commit
  congelado."* Reading protocol reported **read**; no conflict between the request and
  `CONSTITUTION.md`.

  **The brief's premises were checked, not trusted.** Two held — the store regenerates and `219
  passed` is today's number — and one did not: *"sin contradicciones conocidas entre
  README/PLAN/DESIGN"* is false. `README.md`'s unverified list still says `build` records the corpus
  and trace arguments it was given, which OW20 closed on 2026-12-01 when the declaration moved into
  the corpus front matter and the trace (`trace_version` 2). Booked as T3 in the feature document,
  with the executable check that refutes the sentence rather than a quiet deletion.

  **What landed**, one reviewable unit per commit:
  - `odd/tasks/m7-submission.md` — the milestone's specification: S1–S10 quoting the five DoD items and
    the constitutional rules M7 answers to, six tasks with their routes, and that document's own log
    (L1–L5). Two of the five DoD outcomes are the human author's — the video (OW14) and the Devpost
    filing (OW15) — and the document marks their evidence pending instead of assuming it.
  - this entry, and the run id that L19 was missing.
  - `README.md` — the bullet that still described `build` recording the arguments it was given is
    retired (T3). It now states what OW20 made true: the path is a declaration, matched from its tail,
    so a relative and an absolute `--corpus` write the same store; and it keeps the one boundary that
    survives — a copy that preserves the trailing segments is accepted, because `content_hash` binds
    the text and never the place. The check behind the edit is the two-build comparison recorded in
    `odd/tasks/m7-submission.md` L4, not a new test: prose is not executable, and a test that pinned a
    sentence would pin the wrong thing. The edit and the two plan blocks below landed together in
    `3971fe8`, whose message names the plan blocks and not the README hunk; the attribution is
    corrected here rather than by rewriting a commit.

  **Observed** on `docs/m7-submission` after a fast-forward `4264274..94f3a8c` (WSL2, Linux 6.6,
  Python 3.12.3, uv 0.12.14, `relate` v1.3.0, clean tree, no `relate serve` running):
  `uv run python -m autopsy verify` → `store/autopsy.rl: equal — 4 statements, session provenance, 27
  nodes and 34 relationships agree with a rebuild from the committed sources.`, exit 0; `uv run pytest
  -q` → **219 passed**, exit 0, 86.18s; `sha256sum store/autopsy.rl` →
  `8a5c003239c845142d981373525b69955f8e8de4bfdf743609eeb285a609fe95` before and after both commands, so
  neither the report nor the suite moved the deliverable.

  **Two measurements recorded because they change what the house rule measures.** OW20's claim was
  re-proved rather than read: a build with relative arguments and one with absolute arguments, into
  `/tmp/tmp.XlZAeG63yJ`, both exit 0 with the same `27 nodes … 34 edges`, and their manifests differ
  in exactly one field — `"store"`, the bundle's own file name, which OW21 declares. And
  `core.autocrlf` is `true` here with no `.gitattributes`, so the CRLF check counts the working tree
  while the committed blobs are LF; every edit still ends renormalized to CRLF, which is why the diff
  shows only the lines that changed, and the two temporary builds left `git status` clean.

  **Not done here, and named so it is not mistaken for done.** T4–T6 — the freeze checklist, the
  verification on the frozen commit and the closure record — wait on the calendar (freeze Thu 10 Dec
  18:00 CET) and on evidence only the human author can produce: OW14's video and OW15's Devpost
  filing. The human's decision of this session, verbatim, is *"Cierre pre-freeze + addendum
  post-freeze con mi aprobación"*: the closure is written before the freeze with both items declared
  pending, and exactly one documentation-only commit after the filing may paste that evidence and
  move principle VII to `implemented` (§5, S9).

  **Not verified.** The video, the filing, and any platform other than WSL2 x86_64. No CI run for
  this branch: nothing was pushed, and push stays the human's decision every time.

  **The verification this session can honestly record, and its limit.** The numbers above were
  observed on `docs/m7-submission` at `32aa0d5`, the last commit that changes anything a check reads.
  The commit that carries this line changes only `PLAN.md`, `README.md` and
  `odd/tasks/m7-submission.md`, and `verify` compares the store against the committed traces, corpus
  and policies — documentation it never opens — so a re-run on the record commit is expected `equal`
  and is not the same thing as observed. That is why DoD 2 is not declared closed here: it closes on
  the exact submitted commit, at the freeze, with the commit id and the sha256 before and after
  written into the addendum S9 already authorises. `uv run python -m autopsy verify` plus
  `sha256sum store/autopsy.rl` plus `uv run pytest -q`, with `relate serve` stopped, is the whole
  procedure; nothing in it depends on this paragraph being right.
- **L21 (2026-12-06)** — T4 of `odd/tasks/m7-live-path.md`: every current-state claim the live path
  falsified is corrected, and the reversal of OW17 is argued where a reader looks for it (§4, §5 IV
  and here). T3's three runs are the evidence, recorded in that document's "T3 record"; this entry
  summarises them instead of copying the table, and none of it enters `README.md`'s reproduction
  path.

  **OW17 is done, with two gaps named.** The clause that cut it on 2026-12-02 was conditional — "cut
  before the viewer only if secrets risk outweighs the value" — and both sides of that balance moved
  for reasons that are measured rather than asserted. Value: three providers on one task produced
  three different outcomes — `groq` read both documents and decided in 9 steps, `openrouter` decided
  in 3 from the seeded passages without reading anything, and `google` aborted on a logic failure
  after asking `read_document` for a title instead of an id. Risk stayed where §IV needs it: the
  producer is reachable only through `record`, no module on `build`/`demo`/`verify`'s import path
  reaches the transport (an import-isolation test makes that a fact rather than a promise), each
  real run read its key from the environment of its own shell through the human author's hand, the
  loop enforces 12 steps and 40 000 tokens, and no live trace is committed — `traces/live/` is
  git-ignored (S6), so neither `build` nor `verify` ever sees it. What is left is named rather than
  absorbed: two live sessions cannot be built together because `Task 't1'` disagrees on
  `created_at`, which is a design decision about what a task's creation instant means for two
  independent sessions (L17); and `agent.py:306` builds the loop's own id while its malformed-step
  message embeds it, so a digit run could still reach the sanitizer through `error_message` (§2 VI,
  L17).

  **What corrected, one reviewable unit per commit.**
  - `72a4993` — `demo` stopped calling the live path absent. `report.UNVERIFIED`'s fourth entry now
    reads `Live path: an optional producer, exercised by three providers; no live trace is committed
    and two live sessions cannot be built together (\`Task.created_at\`).`, and `DESIGN.md` §7's
    sample of the report's output carries the same line, because that block is documented as the
    shape `demo` prints (the precedent is OW22, L19). Pinned by
    `test_the_unverified_section_does_not_call_the_live_path_absent`, observed RED against the old
    line first; the list still holds four entries, so its length pin did not move.
  - this entry, `README.md` and `AGENTS.md`. `README.md:138-139` no longer says "which this scope does
    not implement": the five variables belong to `record`, which asks one provider for its steps and
    writes one trace under the git-ignored `traces/live/`, and nothing on the five-command path reads
    them. The unverified bullet changed from "The live path does not exist in this cycle" to what is
    true — an optional producer that is not part of the reproduction path, its evidence living in
    the feature document and never in the bundle, the retrieval-quality gap unchanged, and the two
    open halves named above. `AGENTS.md`'s environment table labels both live rows `M7` instead of
    "stretch, M6", and its layout block lists `agent.py`, `transport.py`, `record.py`, `paths.py` and
    `queries.py` — one edit, made once, which is what L12 said T4 would do — while its `__main__.py`
    line names `record`, the fourth command.

  **Observed** (WSL2, Linux 6.6, Python 3.12.3, uv 0.12.14, `relate` v1.3.0, no `relate serve`
  running, no provider key in the environment): RED first, `assert 'does not exist' not in
  '- Live path: does not exist in this scope (D2).'`; after the change `uv run pytest -q` → **337
  passed**, exit 0 (336 before this unit); `tests/test_report.py` → 20 passed; `python -m autopsy
  demo` → exit 0, printing the new line; `python -m autopsy build --out /tmp/t4-build/autopsy.rl` →
  `31 nodes … 39 edges`, exit 0, written outside the repository so the deliverable was not rebuilt;
  `python -m autopsy verify` → `equal — 4 statements, session provenance, 31 nodes and 39
  relationships agree with a rebuild from the committed sources`, exit 0; `sha256sum
  store/autopsy.rl` → `37a9dbc3dbf6ab036985bcbb3448669f36e402028a148f40528beb4d7fae164b`, identical
  before and after all of it, and `git status` never showed `store/` or `traces/live/`.

  **Not verified.** The `openai` row of the provider table was exercised by nobody (S15): it is
  pinned only against its documented base URL and the client header. A joint build of two live
  traces still fails, as declared above. The residual in `agent.py:306` is named, not repaired.
  Nothing was pushed, so no CI run exists for either commit, and the video (OW14) and the Devpost
  filing (OW15) are untouched by this unit. `PLAN.md` §5 row VII was left as it stands: it describes
  what `docs/m7-submission` recorded at that commit, which is history, and rewriting it would falsify
  it.
- **L22 (2026-12-06)** — The residual L21 named is repaired. It was larger than the one line named:
  `agent.py` built the loop's id and interpolated it into its own malformed-step message, and
  `transport._tool_requests` interpolated the provider's `call_id` into four more — five messages
  and one docstring, two modules. The rule applied is the one L17 landed and this unit completes:
  **the id travels in the recorded field, prose carries none of it.** The field is where the
  producer rewrites it to `<session_id>-tc<n>` (`record.assemble`), so `error.of`, the failed
  `tool_call`'s `call_id` and the resolution `traces.py` performs are untouched; what moved is text
  only, and every `kind == "malformed_step"` and every `LogicFailure` type is unchanged. The loop's
  message now reads `a tool call to read_document has arguments the wire cannot encode: <reason>`
  (`agent.py:255`), naming the tool and not the call, and `_UnencodableArguments`'s docstring says
  why: the id is the producer's to translate. The wire's four refusals name `{position}`, the list
  index — always a small integer no rule can read as a datum — and keep the function name where they
  had it (`transport.py:550`, `:554`, `:561`, `:566`).

  **The measure is the sanitizer's own pattern**, `(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)`, not a
  paraphrase of it: two tests assert that no such run appears in a message that carries a provider
  id shaped like one. `test_a_provider_id_that_looks_like_a_card_never_reaches_the_error_message` in
  `tests/test_agent.py` drives `run()` with `call_id="4111111111111111"` and a set as arguments; its
  twin in `tests/test_transport.py` serves the same id from the stand-in with `arguments: "soon"`.
  Both assert the positive half too — the id still reaches `fields["call_id"]` and `fields["of"]`,
  the tool is still named — so the repair cannot be satisfied by dropping information instead of
  moving it. A third change flips the pin that had recorded the old behaviour:
  `test_unencodable_arguments_end_the_run_as_a_malformed_step` now asserts the id is **absent** from
  `error_message`, with the reason in one comment line.

  **Observed** (WSL2, Linux 6.6, Python 3.12.3, no provider key in the environment, no network). RED
  first, against the unrepaired tree, on the message text and not on a fixture:
  `tests/test_agent.py:460`
  `assert <re.Match object; span=(10, 26), match='4111111111111111'> is None`, where the message was
  `tool call 4111111111111111 (read_document) has arguments the wire cannot encode: …`;
  `tests/test_transport.py:993` the same assert over
  `malformed_step: tool call 4111111111111111 (read_document) has arguments that are not JSON`; and
  the flipped pin at `tests/test_agent.py:435`. GREEN after the change: `tests/test_agent.py` and
  `tests/test_transport.py` together **94 passed**; `uv run pytest -q` → **339 passed**, exit 0 (337
  before this unit). `git.exe diff --stat` is 6 files, and two of them are prose.

  **Not verified.** `sanitize.py` was not touched and its wall did not move: this unit makes the
  messages stop carrying ids, it does not make the sanitizer smarter about them. Nothing was pushed,
  so no CI run exists, and the joint build of two live traces (`Task 't1'`) stays open, as declared
  above.

- **L23 (2026-12-09)** — Human's request, verbatim (excerpt; the full text is
  `odd/tasks/m7-submission.md` L7): *"Cerrá el milestone M7 en este repositorio … ENTREGABLE: la
  evidencia de T5 re-observada sobre el commit final, el registro de T6 en PLAN.md §5, el estado de
  S3/S4 escrito sin adornos, y el id del commit que se entrega."* Reading protocol reported **read**;
  no conflict between the request and `CONSTITUTION.md` — it asks for M7's own remaining scope (T5,
  T6), it keeps S1's freeze and S10's prohibition, and it invents no evidence for the two human items.

  **T5, re-observed rather than inherited.** The brief's figures were the premise, not the evidence, so
  the three commands ran again on the branch fast-forwarded to `be0aff0` — the commit `main` carries,
  and the last commit whose tree any check reads. Observed 2026-12-09 (WSL2, Linux 6.6, Python 3.12.3,
  uv 0.12.14, `relate` v1.3.0, git 2.51.0.windows.1, clean tree, no `relate` process at all
  (`pgrep -af bin/relate` empty, and no `relate serve` in `ps -eo pid,args`),
  so no server held the bundle's exclusive lock): `uv run python -m autopsy verify` →
  `store/autopsy.rl: equal — 4 statements, session provenance, 80 nodes and 128 relationships agree
  with a rebuild from the committed sources.`, exit 0; `sha256sum store/autopsy.rl` →
  `f40f6eabfa548d7d35e92d2f80e5e75832a682c6978d9dcab81eab3967198bf6` before and after that run;
  `uv run pytest -q` → **360 passed**, exit 0, **385.70s**; the same sha256 after the suite, and
  `git status` clean throughout. The brief reported `302.49s` for the same 360 tests on the same disk;
  this run measured `385.70s`, which is recorded because S6 asks for the observation and not for the
  number that was expected.

  **T6, in the wording S5 allows.** `PLAN.md` §5's row for principle VII reads **closed with gaps**,
  the two gaps named by id — DoD 3 (OW14, the video) and DoD 4 (OW15, the Devpost filing) — and every
  claim that stays unverified listed rather than absorbed: the viewer's Q1B readability, retrieval on a
  four-document corpus, the `openai` row of the provider table, a joint build of two live traces,
  concurrency, any platform other than WSL2 x86_64, and CI for this branch, which no run supports
  because nothing was pushed. §3 M7 carries the same outcome as its status at close, so the milestone
  and the principle cannot disagree.

  **Not done, and not implied.** S3 and S4 stay `pending` in §4: the video and the filing are the human
  author's, they do not exist as of this commit, and nothing here claims them. S9's addendum — one
  documentation-only commit after the filing, on the human's explicit authorisation — is the only route
  that moves principle VII to `implemented and verified`. No push, no pull request, no merge:
  `docs/m7-submission` stops where it is.


- **L24 (2026-12-09)** — Two corrections to L23 as it first landed in `9294a9f`, and the re-observation
  that closes the gap L20 named.

  **The process check was written wrong.** L23 said "`pgrep -f relate` answering nothing", which is not
  a check: that pattern matches this session's own launcher, because the repository path contains
  `relate-hackathon-2026`, so it answers with a live PID and would read as a server. What was actually
  observed, and what L23 now says, is narrower and true: `pgrep -af bin/relate` is empty and `ps -eo
  pid,args` carries no `relate serve` (nor any other `relate` subcommand), so no process held the
  bundle's exclusive lock while `verify` and the suite ran. The distinction matters for S2: a false
  positive here would make the precondition unfalsifiable, which is the shape §VII rejects.

  **The record commit is itself verified.** L20 recorded that a re-run on the record commit was
  "expected `equal` and … not the same thing as observed", and stopped there. This session closed that:
  after `9294a9f` landed, `uv run python -m autopsy verify` on that exact commit answered
  `store/autopsy.rl: equal — 4 statements, session provenance, 80 nodes and 128 relationships agree
  with a rebuild from the committed sources.` with exit 0, and `sha256sum store/autopsy.rl` returned
  `f40f6eabfa548d7d35e92d2f80e5e75832a682c6978d9dcab81eab3967198bf6` before and after — the clean
  tree at `9294a9f` (`git status` empty, no `relate` process). The commit that carries this line
  differs from `9294a9f` in prose only: `git diff --stat 9294a9f` is this entry, the corrected
  sentence in L23 and the matching one in `odd/tasks/m7-submission.md`. So the id the submission
  names is `9294a9f` or its successor by exactly that diff, and which of the two is `git show
  --stat`, not a claim here.

  **Not verified, unchanged.** The suite was not re-run on `9294a9f`: it reads `src/`, `tests/`,
  `traces/`, `corpus/`, `policies/` and `store/`, none of which the record commit touches, and its
  385.70s run at `be0aff0` is the one recorded. The video (OW14) and the filing (OW15) remain the
  human author's and remained absent when this entry was written.

- **L25 (2026-12-09)** — Human's instructions, verbatim: *"Mergea a main."* and then *"Dale. También
  haz push."* The first authorised the merge; the second authorised recording it here and delivering it.

  **The merge was a fast-forward, not a merge commit.** `docs/m7-submission` was `main` plus
  `9294a9f` and `7686627`, so `git.exe merge --ff-only docs/m7-submission` moved `main` from
  `be0aff0` to `7686627427b2cd279b3f06756e02306500c6f511` and wrote no new object; `git rev-parse main
  docs/m7-submission` answered that one id and the tree stayed clean. `autopsy verify` then ran on
  `main` itself — not on the branch — and answered `store/autopsy.rl: equal — 4 statements, session
  provenance, 80 nodes and 128 relationships agree with a rebuild from the committed sources.`, exit 0,
  with the bundle's sha256 `f40f6eab…7198bf6` identical before and after.

  **The push is the one delivery act of the session, and it is the human's.** `git.exe push origin main`
  answered `9da141a..7686627  main -> main`, exit 0, and `git.exe fetch` then read `origin/main` as
  `7686627427b2cd279b3f06756e02306500c6f511` — the same id as local `main`. It is recorded because it
  was authorised and observed, not because an agent may repeat it: S10 stands, and the next push needs
  the same explicit instruction.

  **What the push carried and what it did not.** Three commits: `be0aff0` (the M6 picker fix that was
  already ahead of `origin/main`), `9294a9f` and `7686627` — `PLAN.md` and
  `odd/tasks/m7-submission.md`, nothing else. No source, no test, no trace, no store byte and no viewer
  file changed, so `verify`'s answer is the one `be0aff0` already carried. M7 stays *closed with gaps*:
  DoD 3 (OW14, the video) and DoD 4 (OW15, the filing) remain the human author's and remain absent, and
  S9's documentation-only addendum is still the only route that moves principle VII to `implemented and
  verified`.

- **L26 (2026-12-09)** — The push produced CI evidence, so §5's row for VII no longer says none exists.
  Two `tests` runs on `main`, read with `gh.exe` (this time its stdout survived a redirect to a file,
  which `AGENTS.md` warns it does not survive a pipe): `48308295498` on `7686627`, **success** in 22s,
  and `48308416860` on `8d63132`, **success** in 21s. The suite therefore also ran on a Linux runner at
  the delivered commit, which is the one thing this session's local observation could not establish. It
  stays evidence and never a gate (R5): no delivery decision depends on it.

  L23's "no run exists for `docs/m7-submission`, because nothing was pushed" was true at `9294a9f` and
  is history, not a claim about today; the current-state row in §5 and the feature document's log carry
  the observation instead. Nothing else moved: no source, no test, no store byte, and DoD 3 (OW14) and
  DoD 4 (OW15) remain the human author's and absent.

- **L27 (2026-12-10)** — The filing and the attestation arrived, so S9's addendum is the commit that
  carries this entry, and M7 closes as **implemented and verified** instead of *closed with gaps*.

  The human's messages, verbatim: "Sí hay URL de DevPost:
  https://devpost.com/software/agent-autopsy-nfwtyx" and "Ya esta entregado, submitted." The one claim
  no agent observation can supply was asked for explicitly — whether the take shows the four statements
  of `queries/` live against the committed bundle and the `verify` line, without editing out a failure
  — and the author answered "Sí, la toma lo muestra" ("Atestiguo que se ven Q1A, Q1B, Q2, Q3 y la
  línea de verify, sin cortes").

  **Observed on the page.** The default fetch answered **HTTP 403** (bot protection, which says nothing
  about the page); `curl` with a browser user agent answered **HTTP 200**, 132 438 bytes, carrying the
  title `Agent Autopsy | Devpost`, the `Submitted to` badge for `Relate by Neo4j Hackathon`, the
  repository link, an embedded `youtube.com/embed/TxtENVLjagU` and the declared built-with tags. It was
  read as public HTML, not from an authenticated submitter view: "submitted" rests on Devpost's badge
  plus the author's statement, never on an agent step that filed it.

  **Earlier in the same session.** Two docs-only commits went out before the addendum and are recorded
  here because they are this session's acts: `72413ce` (the video upload, `odd/tasks/m7-submission.md` L11) and `8e982bc`
  (`README.md`'s five-command block printed `350 passed`, a count older than the `data-mass` work; the
  parent tree measures `uv run pytest -q` → **360 passed in 231.18s**, the figure `PLAN.md` §5 row VII
  already carried, and the two submission scripts that called that README edit uncommitted now say it
  is committed). The push the human asked for — "Haz commit & push de lo que quede pendiente" — read
  `6a2dc9a..8e982bc  main -> main` and produced `tests` run `48666599434` on `8e982bc`, **success**. S10
  stands: the next push needs the same explicit instruction. Nothing in any of these commits touched
  `src/`, `tests/`, `queries/`, `corpus/`, `policies/`, `traces/`, `store/` or `viewer/`, so no suite or
  `verify` number is restated here beyond the one just measured against the README's claim.

  **The push and its run.** `git.exe push origin main` answered `8e982bc..e79dab0  main -> main`, exit
  0, on the human's explicit instruction of this session, and `tests` run `48667843945` on `e79dab0` is
  **success** (21s window, `gh.exe run watch --exit-status`). That makes five green `tests` runs on
  `main`, §5 row VII lists all five, and this record commit's own run is deliberately not written here:
  a commit cannot cite the run it triggers, which is why L26 recorded the runs before it.
