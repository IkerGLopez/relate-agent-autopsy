# M1 — trace format, three curated traces, sanitizer

Feature branch `feat/m1-traces`, off `main`. Plan authority: `PLAN.md` §3 M1 and `DESIGN.md` §4.
This document is the specification a worker reads; it quotes rather than restates.

## Specs

- **S1** — `DESIGN.md` §4.1: "One file per session: `traces/s1.json`, `traces/s2.json`,
  `traces/s3.json`." Each carries `"trace_version": 1` and a `sanitizer` block.
- **S2** — DoD 1: "All three traces load and validate against the `trace_version` contract (a test
  fails if a field is missing or unknown)." Per §4.2: "Unknown fields: strict reject", the error
  names the path (`steps[2].foo: unknown field`), `x_`-prefixed keys "ignored and preserved
  verbatim", unsupported versions fail with `unsupported trace_version: <n>`.
- **S3** — DoD 2: "The sanitizer test **fails first** on a planted token/email fixture and passes
  after the scrubber runs." Per §4.5 the two classes are asymmetric: a secret-shaped *key* is
  redacted with `[REDACTED]` and the key is kept; a secret-shaped *value* or personal data makes
  the build fail with nothing written.
- **S4** — DoD 3: `grep -riE '(api[_-]?key|token|password|@[a-z0-9.-]+\.)' traces/` "returns no real
  secret or personal datum — the check and its result are recorded in the log."
- **S5** — DoD 4: "Session 3 contains a failed call, its error, and its retry, as distinct steps."
  Per §4.4: the retry is its own step, `error_kind` is closed to `timeout`, `rate_limit`, `network`,
  `provider_error`, and `error_message` is truncated to 200 characters.
- **S6** — Approved narrative (2026-11-28, this session): `s2` = duplicate-charge refund 4200 EUR
  (`customer:globex`), then `s1` = refund approvals 4800 EUR (`customer:acme`), both reading
  `doc-poison#0` with `cited_markers: []`; `s3` = late-delivery compensation, decision
  `waive_late_fee` 250 EUR (`customer:initech`), reading `shipping-faq#0` after a timeout and retry,
  and covered by **no** policy. Exactly one decision without a policy, zero `non_covering`
  decisions, so both readings of Q3 agree. `model` is `replay:fixture-1`: no live provider.
- **S7** — `DESIGN.md` §6.1: chunks are 400 characters with 80 of overlap, documents read as UTF-8
  and "ordered by path"; "A trace that references a chunk records `text_sha256`; the builder
  recomputes it from `corpus/` and fails the build on a mismatch." R10 requires the chunk boundary
  rule to exist before traces are curated, so the chunker lands here, not in M2.
- **S8** — `AGENTS.md`: Conventional Commits, one commit per reviewable unit (~400 authored lines)
  with its tests and its documentation, "No push, no pull request, no merge".

## Tasks

| ID | Task | Spec | Route | Commit |
| --- | --- | --- | --- | --- |
| T1 | `traces.py`: schema walker, reference checks; `tests/test_traces.py` | S1 S2 S5 | inline | `b6a6df5` |
| T2 | `sanitize.py`: key redaction, value refusal, idempotence; `tests/test_sanitize.py` | S3 | inline | `4f259ee` |
| T3 | `corpus.py`: front matter, 400/80 chunking, `text_sha256`; the two corpus documents | S6 S7 | inline | `0e8af56` |
| T4 | Curate `traces/s1.json`, `s2.json`, `s3.json` and sidecars; `tests/test_traces_committed.py` | S1 S4 S5 S6 | inline | `8803376` |
| T5 | Close M1 in `PLAN.md` (DoD, OW7, §5 V/VI); record the `grep`; validate `DESIGN.md` §4 | S1–S8 | inline | this commit |

## Log

- **L1 (2026-11-28)** — Human's request, verbatim: *"Vamos a ir con M1. Dime qué se va a hacer y
  cómo se va a hacer."* Read-only framing: the plan was explained, nothing written.
- **L2 (2026-11-28)** — Human chose *"Draft the narrative for your approval first"*, then approved
  the draft as written (*"Aprobar tal cual y arrancar"*). S6 is that approved draft verbatim in
  content. Two reconciliations taken with it: Q1 anchors on `s2` (4200) because `DESIGN.md` §7
  renders that row, while §4.1's 4800/`s1` stays a format illustration; and the demo carries no
  `non_covering` decision, so Q3's expected set is the same under either reading of §2.4.
- **L3 (2026-11-28)** — `corpus/refunds.md` declares `doc_id: doc-poison` in front matter rather
  than being named after it: `DESIGN.md` §4.1 fixes the id `doc-poison` and §7 fixes the path
  `corpus/refunds.md`, and names must match the design without editing it.
- **L4 (2026-11-28)** — Closed at `8803376`, the last code commit; the documentation closure rides in the
  commit that carries this log. `uv run pytest -q` → 68 passed; the `grep` of DoD 3
  returns no match over `traces/` and none over `corpus/`. One claim corrected after the fact: the
  `Risk: item 3` line of `4f259ee` over-declared, because nothing consumes `load_trace` yet; the risk
  is `none` and no verifier was due (recorded in `PLAN.md` §8 L8). Native assessment of the branch
  against `main`: risk **medium**, `reviewDue` **false** (`under_budget`), 2460 changed lines.
