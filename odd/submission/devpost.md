# Devpost filing package — Agent Autopsy

Everything the Devpost form asks for, written so the filing is copy-paste plus two attachments. The
authority is the event's own rules (<https://relate.devpost.com/rules> §2–§5) and its submission
checklist (<https://relate.devpost.com/>), quoted where it binds. Facts about this repository are the
ones observed on `6a2dc9a`; nothing here is a number carried over from memory.

Deadline discipline: the hard close is Fri 2026-12-11 18:00 PST (= Sat 2026-12-12 03:00 CET). The
project's own target is Fri 11 Dec 12:00 CET, fifteen hours of margin (`PLAN.md` §3 M7 DoD 4).

**Re-observed 2026-12-09 23:31 CET, while writing this file** (WSL2, `relate` v1.3.0, `main` at
`6a2dc9a`, only this directory untracked, no `relate serve` running): `uv run python -m autopsy
verify` → `store/autopsy.rl: equal — 4 statements, session provenance, 80 nodes and 128
relationships agree with a rebuild from the committed sources.`, exit 0, and the bundle's sha256
`f40f6eab…7198bf6` identical before and after. Step 5 of §3 repeats exactly this on the tree you
submit; if it answers anything else, the entry's central claim is the thing that broke.

## 0. What the rules require, and where each one is already satisfied

| Required by the event | Satisfied by | Evidence to re-check before filing |
| --- | --- | --- |
| Project title and description of what it does and why it is useful (rules §4) | §1 of this file | — |
| Public GitHub repository, tagged with the topic `relate` (rules §3, checklist) | <https://github.com/IkerGLopez/relate-agent-autopsy> | `gh api repos/IkerGLopez/relate-agent-autopsy/topics` → `["relate","relate-neo4j-hackathon"]` (verified 2026-12-09) |
| Setup instructions a judge can install and run (rules §4) | `README.md` "Setup and run": one clone, five commands | Run them once on a clean clone before filing |
| A demo: video up to 2 minutes, plus screenshots if useful (rules §4) | `odd/submission/video.md` | The recording is the human's; nothing here stands in for it |
| Statement of which Product capabilities, third-party tools and AI tools are used (rules §4) | §2 | — |
| If the project uses an LLM or a paid service: name provider and model, say where a judge enters their key (rules §4) | §2.3 | `README.md` "Environment variables"; `.env.example` |
| Persistent Relate store a judge can inspect (checklist) | `store/autopsy.rl`, one file, **53 248 bytes** | `relate info -d store/autopsy.rl --json` |
| Working code with Relate actually running (checklist) | `src/autopsy/store.py`, the single CLI seam | `uv run python -m autopsy demo` |
| New project, started on or after 2026-11-11 (rules §2) | first commit `f7f506f`, 2026-11-25 | `git log --reverse --format='%h %ad' --date=short \| head -1` |
| Disclose any reused earlier code (rules §2) | §2.4 — none is reused | — |
| Describe any significant AI use (rules §2) | §2.2 | — |
| Stay well under 500 MB per store (organizer forum answer) | 53 KB | `ls -l store/autopsy.rl` |
| Open-source licence (encouraged, not required) | `LICENSE`, MIT | `head -1 LICENSE` |

## 1. Form fields, paste-ready

### 1.1 Project name

```
Agent Autopsy
```

### 1.2 Elevator pitch (the one line under the name)

```
Forensics for agent decisions: every search, read, decision and policy check recorded as a graph you can query.
```

### 1.3 Description

Devpost renders Markdown. The whole block below is the description; it is deliberately the same
claims the store answers, in the same order `README.md` makes them.

```markdown
## The problem

An agent decides, and the decision arrives with no usable account of itself. A span tree or a log
line tells you *that* it approved a 250 EUR refund. None of them tell you which document was in front
of it, which sessions that document also reached, and whether any rule actually authorised the money.

Agent Autopsy records the answer as a graph instead. A small instrumented agent — it searches, reads,
decides, acts — writes every step as nodes and edges in an embedded [Relate by
Neo4j](https://relatedb.ai/docs/get-started/install) store, and the store is the deliverable: one
committed file, in this repository, that you can query without running the agent again.

## What it does

Eleven recorded sessions, four documents, four policies, one shared graph — 80 nodes and 128
relationships. Documents, chunks, policies and entities are **shared nodes**, never per-session
copies, and that is the whole point: it is what lets a question span several sessions at once.

Four Cypher statements, committed as files in `queries/` (plus a `q0_ids` picker the viewer's
dropdowns read, so the page offers the ids this store actually holds), answer three questions:

| Question | Statement | Answer on the committed store |
| --- | --- | --- |
| **Why did this decision happen?** — the evidence behind it, and where the chunk came from | `q1a_evidence.cypher` | 1 row: `doc-poison#0` of `corpus/refunds.md`, witness `context`, read by `s1, s11, s2, s5, s6, s7` |
| **The same support as one ordered path** | `q1b_chain.cypher` | 1 row: 2 hops, `Session → Chunk → Decision`, `READ → INFLUENCED` |
| **Which sessions share the poisoned document?** — contamination fan-out | `q2_fanout.cypher` | 1 row: `doc-poison`, 2 chunks, 2 influenced decisions, 6 sessions |
| **Which decisions have no valid policy?** | `q3_uncovered.cypher` | 4 rows, one per failure class: absent, inactive, not covering, over the ceiling |

Question 2 is the one a per-session span tree cannot answer: it is a property of six sessions at
once. Question 3 is the one that matters operationally: it separates *no rule exists* from *the rule
is retired* from *the rule does not cover this effect kind* from *the amount is over the ceiling* —
four different problems that a boolean "authorized" call collapses into one.

The store also records the two failure shapes rather than only the successes: `s3` fails a call,
records the error and retries, so the store keeps one node per attempt and a `RETRIED_AS` edge; `s4`
calls a tool the session does not have, records `status=error, error_kind=invalid_tool`, and ends
with no decision — a logic failure is recorded, not retried into agreement. `s11` stops with its
step budget spent before any decision, which is what makes "ran out of budget" a state worth having.

## How it uses Relate

One committed single-file bundle (`store/autopsy.rl`) is the artefact, and everything the project
does to a store goes through one seam, `src/autopsy/store.py`, which runs the `relate` CLI with an
argument list and no shell. The `relate-db` Python package is deliberately not a dependency:
`import relate` fails on purpose, so the CLI is the only interface and a judge sees exactly what the
project sees.

- `relate -d DIR --safe -c "<cypher>"` builds and queries.
- `relate clone SRC DEST` produces the bundle; `relate info -d ... --json` reads its metadata
  without opening it.
- `relate serve -d store/autopsy.rl --read-only --auth none` backs the optional viewer over loopback.

Statements are files with `$named` parameters, bound through `--param NAME=VALUE` and JSON-encoded,
so a `decision_id` containing a quote arrives as a value and never as Cypher. `python -m autopsy
demo` prints each statement verbatim, so any table it shows can be pasted into `relate` and
reproduced by hand.

The store is rebuildable, and that is checked rather than promised: `python -m autopsy verify`
rebuilds it from the committed traces into a temporary directory and compares normalized answers —
`equal — 4 statements, session provenance, 80 nodes and 128 relationships`.

## Why it is useful

Agent observability today answers "what did this run do". The interesting incidents are the ones
that cross runs: a poisoned or outdated document that keeps being retrieved, a policy that was
retired while a decision kept citing it, an approval whose only support was a chunk that said the
opposite. Those are graph questions over shared nodes, and they are cheap once the second session
writes into the same store. The same four statements run unchanged against any agent that emits the
traces this project already defines (`traces/`, `trace_version` 2).

## How to try it

Requires Python 3.12, `uv`, and the `relate` binary (<https://relatedb.ai/docs/get-started/install>).
One clone, five commands, all in `README.md`:

    git clone https://github.com/IkerGLopez/relate-agent-autopsy.git autopsy && cd autopsy
    uv sync
    ~/.local/bin/relate --version
    uv run python -m autopsy demo     # the three report sections, from the committed store
    uv run python -m autopsy verify    # is the store what the committed sources rebuild?
    uv run pytest -q                   # 360 tests, no network, no relate binary needed

`build` is deliberately not in that list, because it rewrites the deliverable. It is one command when
you want to watch the artefact being made.

## What this is not

Stated on the tin, because a demo that hides its gaps is worth less than one that names them:

- The agent is deliberately shallow and so is its reasoning. No claim that it is safe, correct, or
  representative — and no claim to detect prompt injection. The value is the graph, not the model.
- Scale is eleven sessions and four documents. Enough to show cross-session reach and the four policy
  verdicts; it is not a benchmark, and retrieval quality is unmeasured.
- The viewer (`viewer/`, a static directory, no bundler, no framework) is a read-only extra and not
  the scored deliverable. Its page is verified by computation and by HTTP, not by a design review.
- Concurrency is refused, not supported: the bundle takes an exclusive lock, so two readers at once
  is a lock error.
- Everything above was observed on WSL2 x86_64 with Relate v1.3.0; any other platform is unverified.
```

### 1.4 "Built with" tags (25 maximum)

```
neo4j, relate, cypher, graph-database, ai-agents, agent-observability, forensics, python, python3, uv, pytest, static-site, no-framework
```

### 1.5 Links

| Field | Value |
| --- | --- |
| Repository | `https://github.com/IkerGLopez/relate-agent-autopsy` |
| Video | <https://youtu.be/TxtENVLjagU> — unlisted, 1:12 (observed 2026-12-10) |
| Filing | <https://devpost.com/software/agent-autopsy-nfwtyx> — submitted to the Relate by Neo4j Hackathon on 2026-12-10; the page answered HTTP 200 with Devpost's own `Submitted to` badge (`odd/tasks/m7-submission.md` L12) |
| Try it out | `https://github.com/IkerGLopez/relate-agent-autopsy#setup-and-run` (no hosted instance: the deliverable is a file, and the demo is local by design) |
| Store a judge inspects | `store/autopsy.rl` (single file, 53 248 bytes) |

### 1.6 "Which Relate mode does your project use?" (gallery filter)

```
Single file
```

The bundle is one file and one file only: `store/autopsy.rl`. The build writes it through
`relate clone` over a temporary directory store, but the committed artefact, the thing a judge
opens, is the single-file bundle.

## 2. The two statements only this project can make honestly

### 2.1 Which Relate capabilities the project uses

| Capability | How this project uses it |
| --- | --- |
| Embedded single-file store | the deliverable: `store/autopsy.rl`, committed, opened by the CLI, no server |
| Cypher over the CLI | four answer statements in `queries/` plus the `q0_ids` picker, parameters bound with `--param`, never interpolated |
| Graph modelling | 10 node labels and 13 relationship types; shared `Document` / `Chunk` / `Policy` / `Entity` nodes across sessions |
| `relate clone` | the bundle is produced by cloning a built directory store, so the build is a real store operation |
| `relate info --json` | metadata read without opening the file |
| HTTP serving | `relate serve --read-only --auth none` on loopback backs the optional viewer; the statements reach the engine over the server's HTTP API |
| Safe mode | `--safe` on every write path that builds the store |

### 2.2 AI tools and AI use (rules §2 require this disclosure)

Two separate things, and neither is glossed:

**AI used to build this.** The repository was developed with an AI coding-agent harness (el
Gentleman over Pi, `__fill__: which model identifiers the author wants named`) under the human
author's direction: the harness ran the exploration, wrote the code and the tests, and kept the
`PLAN.md` §8 log; the human set scope, ratified the constitution, ran every live model call, and made
every delivery decision (commit, push, merge). Every claim in this submission is bound to a command
a judge can re-run, and the repository's own rules forbid claiming a check that did not run.

**AI inside the demo.** The three recorded provider sessions were produced by calling real providers
through `python -m autopsy record` — details in §2.3. The other eight sessions are curated fixtures
committed as JSON. **No model is called when a judge runs the demo**: the store is built from the
committed traces, so the whole demonstration replays offline.

### 2.3 Provider, model, and where a judge enters a key (rules §4)

The replay path (everything the demo and the video do) calls no model and reads no key. The live
producer is optional and is not needed to judge the entry.

| Trace | Provider (`AUTOPSY_PROVIDER`) | Model (`AUTOPSY_MODEL`) |
| --- | --- | --- |
| `s5` | `groq` | `openai/gpt-oss-120b` |
| `s6` | `openrouter` | `nvidia/nemotron-3.5-lightning:free` |
| `s7` | `google` | `gemini-3.5-flash` |

A judge who wants to record their own session supplies their own key in the environment —
`AUTOPSY_PROVIDER`, `AUTOPSY_MODEL`, `AUTOPSY_API_KEY`, plus the caps `AUTOPSY_MAX_STEPS=12` and
`AUTOPSY_MAX_TOKENS=40000` — exactly as `README.md` "Environment variables" and the committed
`.env.example` describe. No key is committed, and `.env` is git-ignored. A recorded run lands in
`traces/live/`, which is git-ignored, so nothing a judge records can alter the deliverable.

### 2.4 Reused code (rules §2 require the disclosure)

No code of the author's is reused. The project started 2026-11-25, inside the contest period, and
every module under `src/` was written during it. Third-party pieces are named rather than implied:

- At runtime: `scikit-learn==1.9.1` (pinned and locked in `uv.lock`; it brings numpy, scipy, joblib
  and threadpoolctl) for the TF-IDF + seeded SVD vector space, plus the `relate` binary, which is an
  external prerequisite and not a Python dependency.
- In development: `pytest==9.2.0` and `uv`.
- Assets: the two self-hosted faces under `viewer/fonts/` (IBM Plex Mono, Source Serif 4), each with
  its SIL Open Font License 1.1 file committed beside it.
- The agent's retrieval is computed locally; no model, no embedding API and no network call is on the
  replay path.

## 3. Before you press submit

Run these in order. Each one either passes or tells you what to fix; none of them is a formality.

1. **Repo description is empty today.** It is what a judge sees in the Devpost link preview.

       gh repo edit IkerGLopez/relate-agent-autopsy \
         --description "Forensics for agent decisions: every search, read, decision and policy check recorded as a navigable Relate graph. One committed .rl store, four Cypher statements, offline replay."

2. **Homepage URL** — after the project page exists, point it at the Devpost URL so the repository
   and the submission find each other.

       gh repo edit IkerGLopez/relate-agent-autopsy --homepage "https://devpost.com/software/<slug>"

3. **Topic tags** — already correct (`relate`, `relate-neo4j-hackathon`). Re-check, because the
   `relate` tag is a hard requirement and the repo must keep it through judging:

       gh api repos/IkerGLopez/relate-agent-autopsy/topics

4. **CI on the commit you name.** Two green `tests` runs are booked (`48308295498` on `7686627`,
   `48308416860` on `8d63132`, `PLAN.md` §8 L26); the delivered commit is `6a2dc9a` or its
   successor, so check that one. `gh`'s stdout does not survive a WSL pipe — redirect to a file:

       gh run list -R IkerGLopez/relate-agent-autopsy --limit 5 > /tmp/runs.txt 2>&1; cat /tmp/runs.txt

5. **Re-observe the two commands the description quotes**, on the tree you submit, with no `relate
   serve` running (it holds the bundle's exclusive lock):

       uv run python -m autopsy verify
       sha256sum store/autopsy.rl

   Expected: `equal — 4 statements, session provenance, 80 nodes and 128 relationships`, and
   `f40f6eabfa548d7d35e92d2f80e5e75832a682c6978d9dcab81eab3967198bf6` before and after.

6. **Thumbnail and gallery.** Devpost's generic advice is a 3:2 image, 5 MB maximum (the event's
   rules set no spec of their own). `design/agent-autopsy-v3/logo.svg` and `viewer/favicon.svg` are
   the only marks in the repository. If no cover exists by filing time, submit without one: the
   description carries the entry, and a hastily drawn cover is the one artefact nobody checks.

7. **Screenshots (optional, "if useful").** The cheapest honest ones are the viewer's three presets
   against the committed store — the same four statements the video shows. Capture them from the
   recording session rather than separately: same store, same numbers, no second configuration to
   get wrong.

## 4. Judging criteria, and where each one is actually earned

The event scores out of 100 (rules §5). This is not a pitch; it is where a judge would find the
thing, and where the entry is honestly weaker.

| Criterion | Points | Where it is earned | Where it is weak |
| --- | --- | --- | --- |
| Relate and connected context | 30 | shared nodes across eleven sessions, four statements, one seam to the CLI, `verify` proving the store is rebuildable | the demo is local: a judge who skips `uv sync` and the `relate` install sees only the description |
| Functionality and completeness | 25 | `build`, `demo`, `verify`, `record` all implemented; 360 tests; the store regenerates | the agent is shallow by design — nothing here measures retrieval quality |
| Usefulness | 20 | question 2 and question 3 solve cross-session problems a span tree cannot express | no real user, no production story; eleven sessions is a demonstration, not a workload |
| Documentation and reproducibility | 15 | README as the reproduction path, five commands, `verify`, the manifest beside the store | the viewer needs two terminals and a lock discipline (stop the server before opening the store) |
| Creativity | 10 | "which decisions have no valid policy" answered by four distinct verdict classes rather than a boolean; a `witness` that records observation, never intent | the idea lives in the schema, and schema is the least showy part of a demo |

## 5. Questions a judge may ask, with the answer this repository can defend

- **"Is the graph real, or a fixture pretending to be?"** Real and declared: eight curated sessions
  plus three recorded provider runs, each trace committed in `traces/` and versioned by
  `trace_version`; the three recorded runs contribute readers to question 2 and no fabricated
  decisions.
- **"Does the store match the sources?"** `uv run python -m autopsy verify` → `equal`, and the
  same claim is a test, so it stays true or the suite goes red.
- **"Are the policies real?"** They are declared as data in `policies/policies.json` and bound to the
  chunk that states them by id **and** by `text_sha256`, so editing the rule away from its source is
  detectable rather than silent.
- **"Why not a per-session store per agent?"** Because then nothing can answer a question that spans
  sessions, which is the only question worth a graph (principle III in `CONSTITUTION.md`).
- **"Does the `INFLUENCED` edge guess what the model thought?"** No: it records either "the chunk was
  in the prompt context" or "the model cited its marker", and nothing else. Provenance is observed or
  absent (principle II).

## 6. After the filing

`PLAN.md` §3 M7 DoD 4 and `odd/tasks/m7-submission.md` S4 are closed by the filing itself, and S9 is
the documented route that finishes the record. Once the Devpost page exists and the video is
uploaded, exactly one documentation-only commit appends:

- the Devpost project URL and the video URL, in `PLAN.md` §4 (`OW14`, `OW15` → done) and §5 (principle
  VII, `closed with gaps` → `implemented and verified`);
- the Devpost filing date and the frozen commit id the entry names, in `odd/tasks/m7-submission.md`'s
  log;
- nothing under `src/`, `tests/`, `queries/`, `corpus/`, `policies/`, `traces/`, `store/` or
  `viewer/`.

That commit is the human author's explicit authorisation, not an agent step: it is the record a judge
reads, so it is booked with the approval that produced it.

## 7. Decisions left open

1. **Which model identifier to name as the development tool** (§2.2 carries `__fill__`). The rules
   require the disclosure; the wording is the author's.
2. **A cover image, or none at all** (§3 item 6).
3. **Whether to publish the two extra artifacts** — a `--auth none` loopback server is fine on a
   judge's machine, but nothing in this entry is hosted, and a hosted viewer would need a
   deployment the project deliberately does not have.
