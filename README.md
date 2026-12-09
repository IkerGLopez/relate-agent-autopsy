# Agent Autopsy

Forensics for agent decisions. A small instrumented agent searches, reads, decides and acts, and
every step is recorded as a node or an edge in an embedded
[Relate](https://relatedb.ai/docs/get-started/install) graph. The deliverable is that store, committed
to this repository and queryable by a stranger: what the agent had in front of it, what it decided,
what it did, and which policy — if any — supported the decision.

**Status: M0–M6 closed.** M6 closed with one declared gap, named here rather than discovered later:
the Q1B panel is still hard to read, so the viewer's readability is not claimed — its geometry is
verified by computation, not by sight (`PLAN.md` §4 OW16, §8 L17). One clone, then five commands
reproduce the demo from committed sources on a machine that never ran it before. See `PLAN.md` for
scope and sequencing, `DESIGN.md` for the graph, the queries and the report, `CONSTITUTION.md` for
the rules this project holds itself to.

## Use case

The words this README uses, one line each, because a stranger meets them in the same paragraph they
are used:

- **Session** — one agent run: one task and the steps taken to answer it, ending either in the
  decision it committed to or in the failure that ended it. The demo has eleven (`s1`–`s11`), each
  with its own committed trace — eight curated fixtures and three recorded provider runs — and
  nothing is shared between them except the nodes they touched — which is the point.
- **Trace** — the sanitized JSON record of one session (`traces/s1.json`). The store is built from
  traces, never from a live model call, so the whole demo replays offline.
- **Document** — a Markdown file in `corpus/`, one node shared by every session that read it, not a
  copy per session.
- **Chunk** — a slice of a document: the unit the agent retrieves and the unit that carries the
  vector. `doc-poison#0` is chunk 0 of the document `doc-poison`, the vendor copy of the refund
  runbook in `corpus/refunds.md`.
- **Decision** — the one choice a session commits to, named by its action (`refund`,
  `waive_late_fee`).
- **Effect** — what the decision actually does, with a kind and an amount: the thing a policy has to
  authorize.
- **Policy** — a rule declared as data in `policies/policies.json` and bound to the chunk whose text
  states it, by id **and** by `text_sha256`, so a rule edited away from its source becomes
  detectable.
- **Witness** — the observed reason a chunk influenced a decision: `context` (it was in the prompt
  context) or `cited` (the model named its marker). It is never a guess about intent.
- **Edge** — the relationship itself, and the only place a claim lives: `READ` (a session retrieved a
  chunk), `INFLUENCED` (an observed witness), `PART_OF` (chunk → document), `PURSUES` (session →
  task), `DECIDED` (task → decision), `PRODUCED` (decision → effect), `AUTHORIZES` (policy →
  decision). `READ` is deliberately not `INFLUENCED`: retrieval is an offer, influence is a fact about
  a prompt, and that asymmetry is what makes question 1 answerable.

Eleven sessions, four documents, four policies. Session 1 and session 2 both read the same chunk —
`#0` of `corpus/refunds.md`, a vendor copy of a refund runbook — and both leaned on it to approve a
refund. Session 3 waives a late fee instead, and no rule in `policies/policies.json` is of that
effect kind. Session 4 calls a tool the session does not have, and aborts: the store records that
failed call (`status=error`, `error_kind=invalid_tool`) and no decision, no effect and no retry
follow it — principle V's other half, one session after `s3`'s retry. Sessions 5, 6 and 7 are
recorded provider runs: each read two of the three chunks of `corpus/refunds.md` and none of them
records a decision, so questions 1 and 3 keep their rows while question 2 gains readers. Sessions
8, 9 and 10 are curated fixtures that give question 3 one decision per verdict class: a 6000 EUR
refund above both refund ceilings (`VIOLATES:amount_exceeds`), a euro chargeback against a USD
ceiling (`UNSUPPORTED:does_not_cover`), and a goodwill credit whose only rule is retired
(`UNSUPPORTED:policy_inactive`), beside `d3`'s `UNSUPPORTED:no_policy`. Session 11 is the ending
none of the others has: it reads the runbook, gets an answer, and stops with its step budget spent
before any decision, which is the fixture that makes `Session.stopped` worth having. Each policy is
bound to its chunk by id **and** by the chunk's `text_sha256`, so "which policy supported this
decision" is answered by following edges, never by trusting prose.

That gives three questions, and each one is a query file in `queries/` run against the committed
`store/autopsy.rl`. These are the rows the store answers today:

| Question | Query | Bound parameter | Answer on the committed store |
| --- | --- | --- | --- |
| **1. Why did this decision happen?** — the evidence behind it, and where each chunk came from | `queries/q1a_evidence.cypher` | `decision_id=d1` | 1 row: `doc-poison#0`, `corpus/refunds.md`, witness `context`, read by `s1, s11, s2, s5, s6, s7` |
| **1b. The same support as one ordered path** | `queries/q1b_chain.cypher` | `decision_id=d1` | 1 row: 2 hops, `Session → Chunk → Decision`, `READ → INFLUENCED` |
| **2. Which sessions share the poisoned document?** — contamination fan-out across sessions | `queries/q2_fanout.cypher` | `document_id=doc-poison` | 1 row: `doc-poison`, `corpus/refunds.md`, sessions `s1, s11, s2, s5, s6, s7`, 2 chunks, 2 influenced decisions |
| **3. Which decisions have no valid policy?** — absent, inactive, not covering, or over the ceiling | `queries/q3_uncovered.cypher` | none | 4 rows, one per verdict class: `d9` chargeback 300 → `UNSUPPORTED:does_not_cover`; `d3` waive_late_fee 250 → `UNSUPPORTED:no_policy`; `d10` credit 200 → `UNSUPPORTED:policy_inactive`; `d8` refund 6000 → `VIOLATES:amount_exceeds` |

Question 2 is the one a per-session span tree cannot answer: it is a property of several sessions at
once, and it exists because documents, chunks, policies and entities are **shared nodes**, never
per-session copies.

Two declarations, because this is a demonstration and not a product:

- **The agent is deliberately shallow, and its reasoning is deliberately shallow.** No claim is made
  that it is safe, correct, representative, or that it detects prompt injection. The value is the
  graph, not the model.
- **The scale is eleven sessions.** It is enough to show cross-session reach and the four policy
  verdicts; it is not a benchmark, and nothing here measures retrieval quality (see *What is
  unverified*).

## How it uses Relate

- **One committed store, one file.** `store/autopsy.rl` is a single-file Relate bundle, so the
  artefact travels as one file and `relate info` reads it without opening it. A build from the
  committed sources reproduces its answers.
- **One seam, over the CLI.** Everything this project does to a store goes through
  `src/autopsy/store.py`, which resolves the `relate` binary, runs it with an argument list and no
  shell, and owns its error contract. The `relate-db` Python package is neither installed nor a
  dependency, and `import relate` fails on purpose.
- **Statements are files, parameters are bound.** `queries/*.cypher` hold the Cypher with `$names` in
  it; the values reach the engine through `--param NAME=VALUE`, JSON-encoded, so a `decision_id`
  containing a quote arrives as a value and never as Cypher. `python -m autopsy demo` prints each
  statement verbatim, so you can paste it into `relate` and get the same table.
- **Rebuildable, and checked.** `python -m autopsy verify` rebuilds the store from the committed
  `traces/` + `corpus/` + `policies/` into a temporary directory and compares normalized query
  answers, so "the store is the deliverable" stays a checkable claim rather than a promise.

Relate's own store modes, Cypher support and API surface are documented upstream; `DESIGN.md` §0
records exactly which of them this project verified, with the command for each.

## Setup and run

Observed on: Ubuntu (WSL2, Linux 6.6), Python 3.12.3, uv 0.12.14, `relate` v1.3.0, git 2.43 — in a
clone made minutes before the run, with a `.venv` that did not exist yet. One prerequisite is not
optional: **the `relate` binary**. Install it once from
<https://relatedb.ai/docs/get-started/install>; `autopsy.store` then finds it through
`AUTOPSY_RELATE_BIN`, then `~/.local/bin/relate`, then `PATH`. A judge without it cannot run the demo,
and `verify` says so instead of pretending.

One clone, then five commands:

```bash
git clone https://github.com/IkerGLopez/relate-agent-autopsy.git autopsy && cd autopsy

uv sync                         # 1. environment: .venv/ + the locked versions, nothing global
~/.local/bin/relate --version   # 2. the prerequisite answers (Relate v1.3.0)
uv run python -m autopsy demo   # 3. the three report sections, from the committed store
uv run python -m autopsy verify # 4. whether the committed store is what the committed sources rebuild
uv run pytest -q                # 5. the suite (350 passed; see PLAN.md §3 M7 for the run)
```

What you should see, in the same order: `demo` prints a provenance header, the three sections with
their Cypher, and an `Unverified` list, exiting 0; `verify` prints
`store/autopsy.rl: equal — 4 statements, session provenance, 80 nodes and 128 relationships agree with a rebuild from the committed sources.`;
`pytest` is green without a network and without a `relate` binary, because the tests that need the CLI
drive a stand-in process. `demo` reads the committed store and never rebuilds it, so its rows are the
same before and after; its sha256 is not, because opening the store rewrites Relate's internal naming
(`DESIGN.md` §7). Only step 1 touches the network — it resolves the locked
versions, or installs them from a warm `uv` cache — and nothing after it does.

`build` is deliberately **not** one of the five, because it rewrites the deliverable. Run it when you
want to see the artefact being made:

```bash
uv run python -m autopsy build   # traces/ + corpus/ + policies/ -> store/autopsy.rl, prints the counts
```

It accepts `--traces`, `--corpus`, `--policies` and `--out`; each has a default, and `verify` is what
proves the defaults regenerate the committed bundle.

Environment variables are optional on the replay path. `AUTOPSY_RELATE_BIN` overrides where the
`relate` binary lives. `AUTOPSY_PROVIDER`, `AUTOPSY_MODEL`, `AUTOPSY_API_KEY`, `AUTOPSY_MAX_STEPS` and
`AUTOPSY_MAX_TOKENS` belong to `record`, the optional live producer, and nothing on the path above
reads them: it asks one provider for its steps and writes one trace under `traces/live/`, which is
git-ignored, so a run is committed only when it is moved into `traces/` deliberately. `.env` is
git-ignored; the secrets contract is `.env.example`, committed and authoritative, and `AGENTS.md`
carries the same table.

## The viewer (M6 stretch, read-only)

`viewer/` is one static directory: no bundler, no framework, no `package.json`, no `node_modules`.
It reads the committed bundle through a loopback query endpoint, so what it shows is the deliverable
and never a copy of it (`DESIGN.md` §5, amended 2026-12-02).

Two terminals, from the repository root:

```bash
relate serve -d store/autopsy.rl --read-only --http 7699 --auth none   # terminal 1
python -m http.server 8000 --directory viewer                          # terminal 2
```

Then open <http://127.0.0.1:8000/>. Three presets: the evidence behind one decision (Q1A, and Q1B as
an ordered path), the sessions that share one document (Q2), and the decisions no valid policy
covers (Q3). A parameter is a dropdown read from the bundle by `q0_ids`, so the page offers the ids
the committed store actually holds instead of asking a reader to guess one. Each panel prints the
statement it ran. Every node and edge the page draws comes from a
result row of that statement, and node positions come from an identity hash, so two reloads of the
same store produce the same picture. The visual system is `design/system.md`; every token is written
once, in `viewer/styles.css`, and `tests/test_viewer.py` fails if a colour literal appears outside
that block.

`--auth none` is not a shortcut. `serve` in its default mode generates a token and persists it at
`store/autopsy.rl.auth-token`, which puts a file beside the deliverable; the flag is why the
command above leaves `store/` exactly as committed. If the endpoint is not listening, the page says
so with that command on screen instead of rendering an empty graph.

Stop that server before running anything that opens the bundle. The committed store takes an
exclusive lock, so `uv run pytest` while `relate serve` is up fails with
`storage locked: store/autopsy.rl` — observed 2026-12-02, in 22 tests at once. It is the same
refusal «What is unverified» describes for two concurrent readers, applied to the viewer's own
server.
## Where the data lives

| Path | What it is | Exists today |
| --- | --- | --- |
| `traces/` | one sanitized JSON trace per session, versioned by `trace_version`; `<session>/` sidecars hold long model output | yes (M1) |
| `corpus/` | the demo documents as Markdown, referenced by `chunk_id` and pinned by `text_sha256` | yes (M1) |
| `policies/` | the rules as data, one entry per `Policy` node, bound to the chunk that states them | yes (M2) |
| `store/autopsy.rl` | the committed single-file store — **the deliverable** — plus its readable `.manifest.json` | yes (M2) |
| `queries/` | the five statements — the four behind the three questions, plus the picker — with the rows each answers | yes (M3) |
| `src/autopsy/` | the package: the command surface and the Relate seam | yes |
| `tests/` | the pytest suite, one behaviour per test | yes |
| `odd/tasks/` | the specification each milestone was built and verified against | yes |
| `pyproject.toml` · `uv.lock` | dependency manifest and lockfile; the lockfile is the environment | yes |
| `CONSTITUTION.md` · `PLAN.md` · `DESIGN.md` · `AGENTS.md` | rules, scope and sequencing, design, working conventions | yes |

## What is unverified

Stated here rather than left to be discovered:

- **The viewer is a read-only extra, not part of the scored deliverable.** `viewer/` reads the
  committed bundle through `relate serve --read-only --auth none` on loopback, and it answers the four
  statements with the rows the suite pins — observed 2026-12-02 over HTTP v2: one row each for Q1A and
  Q1B at `decision_id=d1`, Q2 at `document_id=doc-poison`, and Q3. Gate G5 closed the same day on the
  human author's observation: identical digests before and after, loopback-only requests, a clean
  console and the pinned rows in all three presets (`PLAN.md` §3 M6, §8 L17). What stays open is
  smaller and declared: that panel is still hard for the author to read, so the page's readability is
  not claimed — its geometry is verified by computation, not by sight — and the v3 identity pass of
  2026-12-03 was judged for appearance by the author, not by a check.
- **The live path exists as an optional producer, and three of its runs are in the committed set.**
  `python -m autopsy record` asks one provider for its steps and writes a trace under `traces/live/`,
  which is git-ignored; a run reaches `traces/` only by being moved there deliberately. Three
  recorded runs against three providers (`groq`, `openrouter`, `google`) are committed beside the
  fixtures, and none of them records a decision or an effect: they add readers to question 2 and
  nothing to questions 1 and 3, whose four rows come from the curated fixtures. Any other provider,
  and the caps under real load, are unverified.
  Every command above still runs from the committed traces: no API key, no network, no live model.
  Retrieval quality stays unmeasured — no recall number, no NDCG, no comparison against a baseline —
  and no claim is made that the ranking is good. The id a provider picks for its calls is not a gap
  either: it stays in the recorded field, where the producer rewrites it to `<session_id>-tc<n>`,
  and no message carries those bytes — so a provider that numbers its calls with a long digit run
  can neither be refused by the sanitizer nor recorded under a foreign id.
- **Principle V is shown for the two recorded failure shapes, and nothing beyond them.** Session 3
  records a failed call, its error and the retry, so the store shows one node per attempt. Session 4
  calls a tool the session does not have: the store records that failure (`status=error`,
  `error_kind=invalid_tool`) and the session decides nothing, so a logic failure is recorded and ends
  the run instead of being retried into agreement. Any other failure handling is unverified.
- **Source paths are declarations, matched by their tail; location is what the check cannot
  establish.** `build` records the path a document and a trace *declare*, not the argument it was
  given, so `--corpus corpus` and `--corpus /abs/corpus` write the same store (OW20,
  `trace_version` 2). What stays open is smaller and stated: the declaration is compared part by part
  from its tail, so a copy that preserves the trailing segments is accepted — `content_hash` binds
  the text, never the place, and a file cannot know where the tree holding it was put.
- **Concurrency is not supported, it is refused.** The bundle takes an exclusive lock, so two
  processes reading it at once is a lock error, not a feature. Every command here is sequential.
- **CI is evidence, not a gate.** The workflow file is committed; a green run on the submitted commit
  is recorded in `PLAN.md` when it happens, and a run that never happened is reported as such.
