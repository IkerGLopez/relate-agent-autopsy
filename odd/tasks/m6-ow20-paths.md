# M6 / OW20 — declared source paths

The last declared defect of the project: `build` records each source path exactly as the
command spelled it, so the store depends on how it was invoked. This document is the spec
(T1–T6) and the log of how it was closed. Read it up to `## Log` before touching `src/`.

## Specs

S1 — the human's request, verbatim: «Vamos a ir con M6. Dime qué se va a hacer y cómo se va a
hacer.» and, from the offered options, the selected one: `Solo OW20, ya`.

S2 — `PLAN.md` §4 OW20, verbatim: "The **semantic** fix stays open: it needs a declared path in
the corpus front matter or the trace (`trace_version` 1→2), validated against the file the way
`text_sha256` already is, plus a rebuild and recommit of the bundle and the observed values in
`DESIGN.md` §3/§4."

S3 — `AGENTS.md`, verbatim: "A commit that touches the store or a committed trace records the
exact command that produced it."

S4 — `AGENTS.md`, verbatim: "The suite must pass on a machine with **no `relate` binary and no
network**: that is what CI is." and "One test per rule, asserting every observable effect of that
rule: exit code, exact streams, and that rejected input left the store and counters unchanged."

S5 — `AGENTS.md`, verbatim: "**One commit per reviewable work unit**, about 400 authored lines.
Code, the tests that pin it and the documentation that describes it travel in the **same** commit,
never as three." and "**No push, no pull request, no merge**: those are the human's decisions."

## Decisions

D1 — **A declared path is validated as the tail of the reached path, compared part by part**
(as written first, its resolved target second — amended after review finding R4-1, L8).
A file cannot know where the tree it belongs to was placed, so the only base-free recomputation of
"where is this file?" is the end of the absolute path the build actually reached. Characters are
not compared: `alcorpus/refunds.md` never satisfies `corpus/refunds.md`. The declared value must be
a POSIX-style relative path with no `.` or `..` segment; anything else is rejected by name.

D2 — **Both artefacts declare their own path, and both declarations are required.** The corpus
declares `path` in its front matter (the file already declares `doc_id` and `title` there); the
trace declares `session.trace_path` and `trace_version` goes 1→2, because §4.2 makes adding a field
a bump and its own commit. An optional field would leave the defect reachable by omitting it.

D3 — **The recorded value is the declared one, and the resolved one stays in memory.** `Document`
and `Trace` keep the path the build actually opened (error messages and the `traces/<session>/`
sidecar lookups need it) and gain `declared_path`, which is what the graph and the manifest write.
The committed values therefore do not change spelling: `corpus/refunds.md` and `traces/s1.json` stay
as they are, so the judge-facing tables of `DESIGN.md` §3/§7 and the demo output keep their text.

D4 — **Route: inline, test-first, one branch.** The corpus half and the trace half share the
validation rule and the writer, so they are one unit of behaviour, not two independent ones.

## Tasks

| ID | Task | Spec | Route | Commit |
| --- | --- | --- | --- | --- |
| T1 | The shared declared-path rule in `src/autopsy/paths.py`, with its rejection messages | S2, D1 | inline | `fix(traces): ...` |
| T2 | `trace_version` 1→2: required `session.trace_path`, validated on load | S2, D2 | inline | same commit |
| T3 | Corpus front matter: required `path`, validated on load | S2, D2 | inline | same commit |
| T4 | Build and manifest record the declared path; graph and demo unchanged in text | S2, D3 | inline | same commit |
| T5 | The three committed traces and the two corpus documents declare their paths | S2, D3 | inline | same commit |
| T6 | Rebuild and recommit the bundle and the manifest, recording the exact command | S2, S3 | inline | same commit |
| T7 | `DESIGN.md` §2.1/§4.1/§4.2 and `PLAN.md` §4/§8 updated; OW20 closed | S1, S2 | inline | same commit |
| T8 | Full suite, `verify` and `demo` green from a clean shell; no `relate` needed by the suite | S4, S5 | inline | evidence, not a commit |

## Log

L1 — 2026-12-01, verbatim: «Vamos a ir con M6. Dime qué se va a hacer y cómo se va a hacer.» Then,
asked which item to take in the window, the human selected `Solo OW20, ya`.

L2 — Evidence read before starting: `main` at `87d7373`, working tree clean under `git.exe`
(`core.autocrlf=true` makes the WSL `git` report a false dirty tree). `odd/tasks/m6-*.md` did not
exist; `viewer/` and any live-path module do not exist. Re-verification items 1–4 of `PLAN.md` §3
M6 are closed by observation; item 5 is OW20 plus another platform, which needs a machine this
project does not have.

L3 — The stretch items are **not** taken: the window has not opened (today is 2026-12-01; M6 runs
6→8 Dec) and OW20 is the only declared defect left. Recorded here because `PLAN.md` §3 M6 books the
stretches behind a two-full-day condition.

L4 — Implementation on `fix/m6-ow20-paths`, in the order the tests were written. RED first: 29
failures across `tests/test_corpus.py` and `tests/test_traces.py`, which is the fixture declaring
`trace_version` 2 and a `path` the loader did not accept yet. Then: `src/autopsy/paths.py` (new) with
`shape_problem` and `match_problem`; `traces.py` at version 2 with the required `session.trace_path`
and `Trace.declared_path`; `corpus.py` with the required front-matter `path` and
`Document.declared_path`; `graph.py` and `build.py` writing the declaration instead of the reached
path. Two fixture helpers outside the two new test files had to declare where they write
(`tests/test_embed.py`, `tests/test_graph.py`) — they were the only other place that builds a corpus
from scratch, and they failed for the right reason.

L5 — The bundle and its readable half were rebuilt with the default arguments, from the repository
root, at `fix/m6-ow20-paths`:

```
uv run python -m autopsy build
store/autopsy.rl: 27 nodes (2 Chunk, 3 Decision, 2 Document, 3 Effect, 3 Entity, 1 Policy,
3 Retrieval, 3 Session, 3 Task, 4 ToolCall), 34 edges
```

The counts are the ones the committed bundle already had, which is the point: only the recorded
provenance changed. The manifest now names `traces/s1.json`, `traces/s2.json`, `traces/s3.json`,
`corpus/refunds.md` and `corpus/shipping-faq.md`, with `trace_version: 2` on the three sources.

L6 — Independent verification (`gentle-ai-verify`, Risk items 2 and 3) returned PASS on S3, S4 and S5,
and one blocker on S2/T2: `session.trace_path: ""` was accepted, because the loader skipped its path
check for any falsy string and the schema only required `string`. Reproduced: a trace with an empty
declaration loaded, built, and answered `trace_path: ""` from the store — a declaration that names
nothing, recorded as provenance. Fixed inline (the empty string now reaches `shape_problem`, which
refuses it) and the two weak tests it exposed were replaced by tests that pin the messages:
`test_a_declared_trace_path_is_refused_by_shape` (one case per refusal, empty included),
`test_an_undeclared_trace_path_is_refused`, and on the corpus side `test_the_path_declaration_is_required`
plus the exact message per spelling. The earlier shape tests passed with `shape_problem` deleted,
because every spelling they tried also failed the tail comparison — the reason "assert every
observable effect" is a rule and not a preference.

Advisories not taken: `manifest`'s `store` field still echoes `--out` (booked as OW21 in `PLAN.md`
§4), and a one-segment declaration (`s1.json`) stays legal by D1 — the check is the tail of the
resolved path, and a file one directory deep can only claim one segment.

L7 — Second verification pass (same role, scope limited to the fix) returned PASS on the blocker, on
the mutation check and on the suite, with two documentation defects and one S4 gap. Closed all three:
`PLAN.md` still quoted the pre-amend test count; `DESIGN.md` §4.2 never said the corpus `path` is
required or that an empty value is refused; and nothing pinned S4's invariant that a **rejected source
leaves an existing bundle byte-identical** — the CLI check only covered "nothing was written" when no
bundle existed. `tests/test_cli.py` gained the two refusal-leaves-the-bundle-untouched tests, which
need no `relate` binary because the loader refuses before the first statement runs.

The mutation evidence from that pass is kept here because it is the argument that the tests pin the
rules and not the implementation: deleting `paths.shape_problem`, deleting `paths.match_problem`,
dropping `trace_path` from the required list, or restoring the falsy-string shortcut each fails at
least one test.

L8 — The first native review's three advisories were taken the same day, on their own branch
(`fix/m6-path-advisories`), because the human said so: *"Los arreglamos ahora en una rama distinta."*
R4-1 changed the rule — the tail is tried **as written** first and its resolved target second, so a
tree reached through a symbolic link keeps the name the tree gives it (RED observed first: the loader
refused `corpus/refunds.md` reached through a link at `shared/refunds.md`). R3-002 changed the design's
wording, which claimed more than the rule proves. R3-001 added the proof that was missing: a test that
fails when `verify`'s `trace_path` comparison is dropped, mutation-checked by disabling the block.
Evidence is in `PLAN.md` §8 L15; D1 above is amended accordingly (as written, then resolved).
