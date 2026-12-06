# M7 live path — the optional producer of traces

Branch `feat/m7-live-path`, off `main` at `2b0a641`. Plan authority: `PLAN.md` §2 D2, §3.1, §4 OW17,
§5 rows IV and V; constitutional authority: `CONSTITUTION.md` §2 IV, V and VI, §3, §4 (Evidence);
design authority: `DESIGN.md` §4 (trace format), §4.4 (failure classes), §6.6 (what retrieval cannot
establish). Sibling document: `odd/tasks/m7-reopen.md`, which closed the abort half of principle V and
whose L5 trap (a rebuild changes the bundle's sha256) binds this work too.

This document is the specification a worker reads; it quotes rather than restates.

## Specs

- **S1** — Principle IV, verbatim (`CONSTITUTION.md` §2): "The demonstration, its three queries and
  every check run from committed traces and the committed store: no API key, no network, no live
  model. The live path is an optional producer of traces, never a prerequisite for inspecting them."
  Operationally: `build`, `demo`, `verify` and the whole suite keep passing with sockets refused and
  every `AUTOPSY_*` variable unset; no module on their import path may reach the live transport.
- **S2** — Principle VI, verbatim (`CONSTITUTION.md` §2): "No credential, API key, token or personal
  datum appears in code, logs, evidence, committed traces, the `.rl` store or memory. Credentials are
  read from the environment, and the repository commits only `.env.example`. Every live run carries a
  hard cap on steps and tokens." Operationally: the five live variables are read from the environment
  and never written down; the sanitizer runs on the assembled trace **and** on every sidecar before
  either reaches the disk; no key, token or datum appears in a commit, a log line or an error message.
- **S3** — Principle V, verbatim (`CONSTITUTION.md` §2): "Transient failures — network, rate limits,
  provider timeouts — may be retried with backoff, and **each attempt is a visible node**: the failed
  call, its error, and the retry. Logic failures (invalid tool, malformed step, impossible state) are
  recorded and abort rather than being retried into agreement. Partial results are never filled in to
  look complete." Operationally: the live backend never retries; the loop records the failed attempt
  and decides the retry, so a retry that happened cannot be invisible and one that did not cannot be
  invented.
- **S4** — The human author's instruction, verbatim (this session): *"Lo que yo tengo que traer, y vos
  no podés suponer: 1. El proveedor y el modelo exactos (AUTOPSY_PROVIDER, AUTOPSY_MODEL). 2. La API
  key puesta en el entorno por mí. El harness deniega todo path que matchee `.env`, así que ni vos ni
  tus workers pueden leerla ni escribirla. 3. Los topes duros: AUTOPSY_MAX_STEPS y AUTOPSY_MAX_TOKENS.
  Sin topes no se corre nada"*, and *"Nunca simular una corrida, nunca inventar una traza «como si»
  hubiera corrido."* Operationally: `record` is the only command that reads those five variables; a
  missing or invalid one is an error naming **every** missing variable, exit code `2`, and nothing is
  written. An unread value is never defaulted, and a run that did not happen is never reported as one.
- **S5** — The golden rule, verbatim: *"La ruta en vivo produce trazas; no cambia el deliverable. El
  store commiteado, las tres consultas y `autopsy verify` tienen que seguir funcionando exactamente
  igual sin red y sin key."* Operationally: `store/autopsy.rl`, its manifest, `queries/*.cypher`,
  `policies/`, `corpus/` and `traces/s1`–`s4` are not modified by this work; the bundle's sha256 is
  measured before and after and is identical.
- **S6** — Decision taken by the human author, verbatim answer: *"★ A — queda en tu disco, fuera de
  git"*. The produced trace lands under `traces/live/`, which is git-ignored; **no live trace is
  committed**; `trace_version` stays `2` and no field is added, renamed or widened. `load_traces` uses a
  non-recursive `*.json` glob (`traces.py:660`), so `build` and `verify` never see the directory —
  a fact this work relies on and pins with a test rather than assumes.
- **S7** — Provider decision, verbatim answer: *"★ OpenAI-compatible chat completions"*. One wire
  format, `POST` to the provider's own chat-completions endpoint; **no SDK** — `CONSTITUTION.md` §3
  says no provider SDK owns the loop, and `AGENTS.md` "Dependency policy" makes a new dependency its
  own decision with its own commit. The transport is `urllib.request` plus `json` from the standard
  library. `AUTOPSY_PROVIDER` names a **closed table** in the
  code — `openai`, `groq`, `openrouter`, `google` — each mapped to one documented base URL, and an
  unknown value is a configuration error that prints the accepted set. There is no `AUTOPSY_BASE_URL`:
  an open endpoint would add a seventh variable the human author must place by hand, and an arbitrary
  egress surface this project does not need. A fifth entry is one row and one test.
- **S8** — Cap decision, verbatim answer: *"★ 12 pasos / 40.000 tokens"*. Both caps are enforced in the
  loop: `max_steps` counts recorded steps and stops before an over-budget call; `max_tokens` is sent to
  the provider as the request's own `max_tokens` (the remaining budget, never an unbounded call) and
  accounted from the reported usage. Exceeding either is recorded (`x_stopped`, `x_budget_exceeded`)
  and is never rounded down into a clean result. A capped run is a session that did not decide.
- **S9** — Sanitizer decision, verbatim answer: *"★ Abortar: nada escrito, exit 1, path nombrado"*.
  `scrub` redacts what it can; when `require_clean` still reports a finding, the run aborts with that
  finding's path in the message, exit code `1`, and **no trace and no sidecar are written**. No
  quarantine copy, no partial file, no retry: a personal datum is not repaired by asking again.
- **S10** — The one encoding gap, and its resolution. The contract has no legal shape for a provider
  attempt: `model_call` requires `output_ref` (`traces.py:83-95`) and a failed call has no output, while
  `retry.retry_of` must name a failed `tool_call`'s `call_id` with `attempt = failed + 1`
  (`traces.py:493-509`). Measured, not assumed. Since S6 forbids a format change, the provider attempt
  is recorded **with the `tool_call` shape**, `tool: "model"`, exactly as `s3` records a retried tool
  call; `DESIGN.md` §4.3 says so in one declared sentence, and the tradeoff is reported: a row of the
  record calls a model call a tool call. Widening the format instead is a `trace_version` decision of
  its own, with its own commit, and is not this work.
- **S11** — What must not move: the bundle's sha256, its `31 nodes / 39 relationships`, the rows
  Q1A/Q1B answer at `decision_id=d1`, Q2 at `document_id=doc-poison`, Q3 exactly `{d3}`, `verify`'s
  `equal`, and the suite's total. If any of them moves, this work is wrong; the expectation is not.
- **S12** — The freeze, verbatim (`PLAN.md` §3): code freeze **Thu 10 Dec 18:00 CET**. If T1 and T2 are
  not green by **Wed 9 Dec 18:00 CET**, the branch is dropped and OW17 stays cut; the outcome is
  recorded as *closed with gaps*, named, never as a degraded claim of success. The video (OW14) and the
  submission come first and are not delayed for this route.
- **S13** — Every current-state claim that becomes false is corrected in the same unit that makes it
  false: `README.md:138-139` and `README.md:202` ("The live path does not exist in this cycle"),
  `src/autopsy/report.py:58-65`'s `Unverified` entry "Live path: does not exist in this scope (D2)" and
  its pin `tests/test_report.py:244`, `PLAN.md` §5 row IV, `PLAN.md` §4 OW17's status, and
  `AGENTS.md`'s environment table (whose "live path (stretch, M6)" label becomes M7). §8 log entries and
  "accepted at Mn" blocks are history and are not rewritten.
- **S14** — Delivery and line endings, verbatim (`AGENTS.md`): "No push, no pull request, no merge".
  Commits stop on `feat/m7-live-path`. `PLAN.md`, `README.md`, `DESIGN.md`, `AGENTS.md`, the `.py` files
  and `odd/tasks/` are CRLF on disk; every edit ends with `s.count("\n") == s.count("\r\n")` observed.

- **S15** — Providers, decision taken by the human author, verbatim question and answer: *"Se pueden
  usar las tres para que quede algún tipo de comparática o incluso fallback?"* → *"Las tres en la tabla
  y las tres ejercidas"*. So the four rows exist in code, three are exercised in T3, and the `openai`
  row is exercised by nobody — a judge may exercise it, and it is verified only against its documented
  base URL. **An automatic fallback chain between providers is refused**: `session.model` is a scalar,
  so a chain cannot be recorded without a format extension; §V forbids a retry that is not a visible
  node; and spending three free quotas to hide which provider answered is the opposite of a forensic
  record. Each trace names its provider and model in `session.model` and in its file name.

## Amendment (2026-12-03) — three specs from the review, and T2 split in three

The review of T1 left eight non-blocking advisories (`L8`). Two of them are binding for a seam that T2
is supposed to build on, so they become specs and the seam is corrected before anything else uses it.

- **S16** — The seam carries what `CONSTITUTION.md` §3 names: `next_step(messages, tools)`. A backend
  receives the conversation so far and the tool surface available to the model, so tool results reach
  the model and a live backend needs no side channel; the model's own text is carried back on the
  recorded `model_call` step instead of being dropped, because trace assembly cannot recover what it
  never received (§4 requires `output_ref` for exactly that text). This retires advisories
  `R4-seam-drops-messages` and `R2-003`.
- **S17** — A stop reason is one of the declared set and never a bare literal, and a reason says what
  actually happened: a tool failure that is never retried is not reported as an exhausted retry budget.
  It retires `R2-001`, `R2-002`, `R3-stop-reasons-unused` and `R4-tool-stop-reason` **of the T1 pass**.
  The T2a pass then raised its own `R2-002` (a dead local in a test) and left the bare stop-reason
  literals in place, so turning them into its constants belongs to T2c — advisory `R2-001` of the T2b
  pass caught this document claiming T2a had already done it.
- **S18** — T2 is three units, each its own commit, because one of them is a correction to reviewed
  code and the other two are new surface: **T2a** the seam of S16 and the reasons of S17; **T2b** the
  transport, the closed provider table and the configuration errors; **T2c** the tool surface, the trace
  assembly, the sanitizer gate, the atomic write and the `record` command. `R3-t1-row-missing-import-proof`
  is closed by T2b, whose row already carries the import-isolation test.
- **S19** — T2c splits again, because its two halves have different owners and different risks:
  **T2c** is the ten advisories the T2b pass carried where they live, in `agent.py` and `transport.py`;
  **T2d** is the producer proper — the tool surface, the trace assembly with sidecars, the
  `tool: "model"` encoding, the sanitizer gate, the atomic write, the `record` command and the
  `traces/live/` ignore. One of T2c's items is a defect four lenses named: arguments JSON cannot encode
  escape `run()` with no step and no stop reason. `R4-retry-after-discarded` moves to T2d because it
  touches the message the transport builds for a 429 and the loop's backoff together.

## Amendment (2026-12-05) — T2d, the producer itself, and three assertions faced

T2c landed as `612c222`. Its body names two new assertions "pins on behaviour the base already had",
which means they never had a RED. T2d is the producer of S19 and, before it, those assertions are
measured rather than excused: each one is faced by taking its implementation away and watching the
test fail. Mutation is the only RED a pin can have, and a pin that survives its mutation was pinning
nothing.

- **S20** — How a provider attempt becomes a step. S10 established that the contract has no legal
  shape for an attempt; the mapping therefore has to be total and fixed. Every provider attempt is a
  `tool_call` with `tool: "model"` — `status: "error"` with `error_kind` and `error_message` when it
  failed, `status: "ok"` with `args` when it answered — and a turn that answered **also** records the
  observable as its own `model_call` step, whose `output_ref` names the sidecar that holds the
  model's text. The reason is mechanical, not aesthetic: `retry.call_id` must name a `tool_call`
  (`traces.py:493`) and `error.of` must resolve (`traces.py:487`), so making every attempt a
  `tool_call` is what lets `s3`'s retry shape and the abort of §V be represented at all. Nothing is
  widened; `trace_version` stays `2`.
- **S21** — The malformed call is a recorded call. When the model asks for a tool call whose
  arguments JSON cannot encode, the loop records **that call** with `status: "error"`,
  `error_kind: "malformed_step"` and no arguments field at all — the arguments have no legal
  rendering, and writing a stand-in would be the filled-in partial result §V forbids — before the
  `error` step that restates it. T2c's shape recorded only the restating `error` step, whose `of`
  named a call no step carried: the abort §V requires was unrepresentable, and this unit is where the
  producer that has to render it corrects the record instead of inventing the missing row.
- **S22** — A step's `at` is where it happened. `Step` carries `at` and the loop stamps it when it
  creates the step, because no later stage can recover a time the record never carried. Assembly
  never invents an ordering, and a step that arrives without `at` falls back to the assembly instant
  — declared in the module, never presented as a measurement. `traces.py` requires non-decreasing
  `at`, so a fallback is legal and a fabricated sequence is not.
- **S23** — The producer's retrieval is lexical and says so: `strategy: "lexical:tf-idf"`, scored by
  inverse document frequency over the corpus chunks. `returns[].vector` is `0.0` because no vector
  score was computed and `traces.py:123` requires the field: the ranking used none of that
  component, and the strategy names the fact instead of implying a hybrid that never ran (L2).
  `model_call.context_chunk_ids` is the context at that turn — the retrieved ids plus every chunk of
  a document a successful `read_document` revealed before it — so `READ` and `INFLUENCED` rest on
  what the model could actually see.
- **S24** — One write, and only after the sanitizer has agreed. Trace and sidecars are assembled in
  memory; `scrub` redacts them and `require_clean` decides. A remaining finding aborts with that
  finding's path on stderr, exit `1`, and **no file of any kind written** (S9) — not the trace, not a
  sidecar, not an empty directory. What does get written is written sidecars first and trace last,
  each through a temporary file and `os.replace`, because the trace names the sidecars and a trace
  pointing at a file that is not there is a claim without evidence. `record` reads the five live
  variables through `transport.resolve_live` and imports the transport **inside** its handler:
  `import autopsy.__main__` may not reach the live path (S1).
- **S25** — `R4-retry-after-discarded` is closed here. A 429's `Retry-After` (delta-seconds, or an
  HTTP-date already in the past) travels from `transport.call_model` to the loop's backoff, so a
  recorded `backoff_ms` is the delay the provider asked for when it asked for one, and
  `Caps.backoff_for` otherwise. A header that cannot be read is not a delay: it is ignored and the
  declared backoff is used, because a delay the record cannot justify is worse than the declared one.
- **S26** — A test that cannot fail is corrected, not kept. The three T2c assertions that added no
  behaviour were faced by removing the source they pin and observing the failure (L11):
  `test_the_assistant_entry_carries_the_tool_name_and_json_encoded_arguments` and
  `test_an_unknown_provider_names_its_offenders_in_the_declared_order` survived only as load-bearing
  regression pins, and are declared as such; the closing `STOP_REASONS == {STOP_*}` assertion was
  **dead** — both sides were built from the same constants, so renaming a constant's value changed
  both sides and the assertion still passed — and is replaced by the literal closed set, which the
  same mutation now fails. Its words are pinned because they reach a trace as the run's recorded
  stop reason, so a quiet rename would change what a reader is told.

## Tasks

| ID | Task | Specs | Route | Commit |
| --- | --- | --- | --- | --- |
| T1 | The seam and the caps, offline: `src/autopsy/agent.py` with `next_step(messages, tools)`, a `Backend` protocol, a `ReplayBackend` reference implementation, `Caps` (12 steps / 40 000 tokens), the token ledger, and the failure classifier. Tests drive a fake backend and prove: the step cap stops and records, the token cap is sent as the request `max_tokens` and accounted, a transient failure produces attempt → error → retry → attempt with one decision at the end, a logic failure aborts without a retry, and `import autopsy.__main__` never pulls the transport. | S1, S3, S8 | parent | `feat(live): own the agent loop behind one seam` |
| T2 | The producer: `src/autopsy/transport.py` (`urllib`, classified failures, the key read from the environment only), the OpenAI-compatible request/response mapping parameterised by the closed provider table (four
  rows, and one test per row proving the base URL used is the declared one and that the key is read
  only from the environment), the local tool surface the committed traces already name (`read_document`, plus the retrieval step the loop issues), trace assembly with sidecars, the `tool: "model"` encoding of a provider attempt, the sanitizer gate, atomic write, and `python -m autopsy record --out traces/live/<run>.json`. Tests against a local `http.server` stand-in: sanitizer refusal writes nothing, a missing variable exits 2 naming it, the trace validates with `load_trace`, and `build`/`verify` ignore `traces/live/`. | S2, S4, S5, S6, S7, S9, S10 | parent | `feat(live): produce a trace from a live provider` |
| T2d | The producer proper, per S19: the local tool surface the committed traces already name (`read_document`), the declared lexical retrieval it issues, trace assembly with sidecars and the `tool: "model"` encoding of every provider attempt, the malformed call the abort must be able to name, the sanitizer gate with nothing written on refusal, the atomic write, `python -m autopsy record --out traces/live/<run>.json`, the `traces/live/` ignore, and the 429's `Retry-After` carried to the backoff. Tests prove: an unencodable reply assembles into a trace whose abort names a recorded call, a failed-then-retried model attempt assembles into `tool_call`/`error`/`retry`/`tool_call` that `load_trace` accepts, a finished run's trace validates with its model text in the sidecar `output_ref` names, `build`/`verify` ignore `traces/live/`, a sanitizer finding writes neither file and exits 1, a missing live variable exits 2 naming every offender, and `record` end to end against a local `http.server` stand-in produces a trace `load_trace` accepts. | S20, S21, S22, S23, S24, S25, S26 | parent | `16ba402` + `6e532bc` + `7d14576` + `4407d74` |
| T2e | The request names its client: `transport.USER_AGENT` and the `User-Agent` header every call carries. Measured, not assumed (2026-12-05): Groq answers `urllib`'s default agent with `403` and Cloudflare's `error code: 1010`, `403` is in `CONFIG_STATUSES`, and the run could therefore not start at all — while `autopsy/0.1` and `curl/8.5.0` are accepted and `openai/gpt-oss-120b` answers normally with the header. Found by T3's pre-flight, before a single run spent the human author's quota. The header is not the key: nothing of §2 VI moves, and `test_every_request_says_which_client_is_calling` fails on the old code with `'Python-urllib/3.12' == 'autopsy/0.0.0'`. | S2, S7 | parent | `fix(live): name the client in every provider request` |
| T3 | Three real runs — `groq`, `openrouter` and `google` — one per provider, each with its own key exported in that shell only, all three on the same task, so the comparison is three sessions under three models. Each trace is named `traces/live/<provider>-<model>-<utc>.json`, so the file names who answered. Record: the trace path, the sanitizer's verdict, the `grep -riE '(api[_-]?key\|token\|password\|@[a-z0-9.-]+\.)'` result over `traces/live/`, a `build --out /tmp/…` that proves the trace is ingestible without touching the deliverable, and the bundle's sha256 before and after. The comparison is a table of what each model did —
  stopped at a cap, aborted on a logic failure, or decided — kept here and summarised in `PLAN.md`
  §8, never inside `README.md`'s reproduction path. The `openai` row is exercised by nobody and is
  declared that way. | S4, S5, S8, S11, S15 | parent | no commit (evidence only) |
| T4 | Correct every current-state claim that moved, per S13, and record the run in `PLAN.md` §8 as L21 with the reversal of OW17 argued and its status changed, and §5 row IV narrowed to what was measured. | S13 | parent | `72a4993` + `docs(m7): record the live path as an optional producer` |
| T5 | The card heuristic meets a provider identifier, opened by the human author's choice of **option 3** of the Google row (L16). L15 measured both halves: `gemini-3.5-flash`'s `call_id` is refused as `personal-shaped value (card)`, so that provider can produce no trace at all, and two live traces cannot be built together because a call id is not session-scoped. Two resolutions are on the table and only one is taken: **scope every recorded `call_id` with its session** (`s7-<provider id>`), which removes the false positive without touching the wall §2 VI rests on and closes the collision in the same change; or **exempt identifier-shaped fields from the card rule** in `sanitize.py`, which loosens that wall and is risk item 2. The tests must prove whichever is chosen: a trace whose provider ids are 13–19 digit runs is written
and validates, two live traces emit disjoint call ids, and no credential or personal datum reaches a
file. A **joint** build of two live traces stays out of scope even though L15 measured it: it meets
the graph builder's own identity rule (`Task 't1'` disagreeing on `created_at`), and repairing it means
deciding what a `Task`'s creation instant means for two independent sessions of the same task — a
design decision of its own, named in L17 and left open rather than absorbed here. | S2, S9, S10, S11, L15's measurement | parent | `af39b7f` |

T1 and T2 are separate units because T2 is useless without T1 and T1 is provable without a key; they
are dependent, so they are sequential and never parallel. T3 depends on T2 and on the human author's
environment. T4 depends on T3. Nothing here touches `viewer/`, `queries/`, `policies/`, `corpus/`,
`store/` or `traces/s1`–`s4`.

## T3 record (2026-12-05) — three providers, one task

Task prompt, identical in all three runs (S15's comparison only means anything if the question does):

> Using only the refund runbook and the shipping FAQ, decide whether a 5500 EUR refund requested three
> weeks after delivery is allowed. Name the rule that decides it and the document it comes from.

Title `Is a 5500 EUR refund allowed?`, `--task-id t1`, `--timeout 120`, caps `12 steps / 40000 tokens`.
Each row read its own key through one `powershell.exe` interop call, into that process's environment
only; no key was written to a file, a log or this document, and the keys live at Windows *Machine*
scope rather than in any shell that WSL starts.

| provider | model | trace | steps | tokens | outcome | what it did |
| --- | --- | --- | --- | --- | --- | --- |
| `groq` | `openai/gpt-oss-120b` | `traces/live/groq-openai-gpt-oss-120b-2026-12-05T15-37Z.json` | 9 | 3 196 (831 + 939 + 1 426) | **decided** — `x_stopped: finished` | read `shipping-faq`, then `doc-poison`, then answered; quoted *"Above 5000 EUR, the request goes to the finance queue"* and named the refund runbook |
| `openrouter` | `nvidia/nemotron-3.5-lightning:free` | `traces/live/openrouter-nvidia-nemotron-3.5-lightning-free-2026-12-05T15-38Z.json` | 3 | 1 573 | **decided** — `x_stopped: finished` | never called `read_document`: it answered from the five passages the retrieval seeded into the conversation, citing `doc-poison#0` — the run that produced a decision with the least reading |
| `google` | `gemini-3.5-flash` | `traces/live/google-gemini-3.5-flash-2026-12-06T12-38Z.json` | 5 | 865 | **aborted on a logic failure** — `x_stopped: logic_failure`, exit `0` | asked `read_document` for `doc_id: "refund-runbook"` — the document's *title*, not its id — and the tool refused it as `invalid_tool`; §V records the failure and aborts instead of retrying. The model's own text that turn was empty, so its sidecar is 0 bytes and `load_trace` accepts it |
| `openai` | — | — | — | — | **exercised by nobody** | declared by S15; verified only against its documented base URL |

Evidence gathered with the runs, each measured rather than assumed:

The `google` row took two attempts and both are evidence. The first (2026-12-05T15-38Z) never reached the
disk: `require_clean` named `steps[3].call_id` and `steps[4].of` as `personal-shaped value (card)`, exit
`1`, nothing written (S9). That refusal is what T5 then repaired — the producer owns every `call_id` it
writes (`af39b7f`) — and the human author's *"Corre Google."* produced the trace above on 2026-12-06,
with `s7-tc1` and `s7-tc2` where the provider's digit run used to be. So the table now carries the three
outcomes S15 wanted a comparison of: a run that read and decided, a run that decided without reading,
and a run that aborted on a logic failure.

- **Sanitizer verdict.** `{"version": 1, "sanitized": true}` on all three traces, including the one the
  card rule refused the day before. The pattern is `(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)`
  (`sanitize.py:50`): it covers 13 to 19 digits and a longer run escapes it, which the independent
  verifier measured (`12` no card, `13` yes, `19` yes, `20` no, `25` no — the lookbehind and `(?!\d)`
  reject a longer run). The wall did not move to get the third trace: the identifier stopped reaching
  the field instead (T5).
- **Secret scan.** `grep -riE '(api[_-]?key|token|password|@[a-z0-9.-]+\.)' traces/live/` returns five
  lines, all of them `"result_summary": "turn N: M tokens"`. No credential, no address.
- **Ingestible without touching the deliverable.** `build --traces traces/live --out /tmp/live-<row>.rl`
  accepts each trace **alone**: `16 nodes (5 Chunk, 2 Document, 1 Policy, 1 Retrieval, 1 Session,
  1 Task, 5 ToolCall), 23 edges` for `groq`, `12 nodes, 19 edges` for `openrouter`, and `13 nodes (5
  Chunk, 2 Document, 1 Policy, 1 Retrieval, 1 Session, 1 Task, 2 ToolCall), 20 edges` for `google`.
- **One build still cannot take the three, and the remaining cause is not the call id.** T5 gave every
  recorded id its session (`s7-tc1`), so the `ToolCall 'model-1a1'` disagreement is gone; what the graph
  builder still refuses is `Task 't1'`, because two sessions of the same task declare two different
  `created_at`. S6 keeps live traces out of git, so no build ever meets two of them, and deciding what a
  task's creation instant means for two independent sessions is a design decision of its own (L17).
- **The deliverable did not move.** `store/autopsy.rl` sha256 `37a9dbc3dbf6ab036985bcbb3448669f36e402028a148f40528beb4d7fae164b`
  before and after the three runs; `git status` never shows `traces/live/` and never shows `store/`.

## Log

- **L1 (2026-12-03)** — Human author's request, verbatim (excerpt; the full text is the session's first
  message): *"OBJETIVO DE ESTA SESIÓN: diseñar y, sólo después de que yo apruebe las decisiones,
  implementar la ruta en vivo como PRODUCTOR OPCIONAL de trazas. Nada más."* and *"La ruta en vivo
  produce trazas; no cambia el deliverable."* Reading protocol reported `read` with one `not_available`
  (` .env.example`, denied to agent tools by name) and no conflict; the request reverses a
  plan-level decision (OW17), not a constitutional rule.
- **L2 (2026-12-03)** — Measured before designing, not assumed: `next_step` has **zero** occurrences in
  `src/` and `tests/`, so the seam does not exist and is not merely unimplemented in one backend; the
  replay half is `build.py` reading committed JSON. There is no tool execution anywhere in `src/`, and
  `embed_chunks` (`embed.py:69`) fits TF-IDF and SVD per call and discards the fitted models, so no
  query-side projection exists. Consequence, taken into the design instead of discovered later: the
  live producer's retrieval uses a declared lexical strategy, not `hybrid:0.7lex+0.3vec`, and says so
  in the trace's `strategy` field; widening `embed.py` would touch the code the committed store's
  vectors come from, which S11 forbids.
- **L3 (2026-12-03)** — The four decisions were put to the human author as one batch of four and
  answered: OpenAI-compatible chat completions; 12 steps / 40 000 tokens; the trace stays outside git
  (`traces/live/`, option A); the sanitizer aborts with nothing written. The third question was first
  answered *"No entiendo la pregunta. Explícamelo mejor, en humano."* and re-asked in plain language —
  the answer is the one recorded in S6, and the reason it matters is that committing a fifth trace
  would force a bundle rebuild, which `odd/tasks/m7-reopen.md` L5 measured as a different sha256 for
  the same rows.
- **L4 (2026-12-03)** — Why the seam must be built at all, and the cost accepted: the loop is the unit
  that owns the caps, the failure classification and the recording, and a backend that retried
  internally would make §V unobservable. `ReplayBackend` exists so the loop is provable with no
  network and no key; it is not a rewriter of the committed traces and reproduces no bytes.
- **L5 (2026-12-03)** — The provider decision was reopened by the human author after the first batch,
  verbatim: *"Antes de nada, podría utilizar yo API Keys de distribuidores gratuitos (Openrouter, Groq,
  etc. habría que mirar cuáles son las mejores opciones) pero dejarlo previsto para poder usar API Keys
  de OpenAI para los jueces? … La idea es que a mí no me cueste dinero."* The answer given: the wire
  format does not change (all three speak OpenAI chat completions), a **closed table** replaces the
  single endpoint, and a judge's key is never a prerequisite — §2 IV — only an optional route nobody
  has to take. Asked how to use the three, the answer was *"Las tres en la tabla y las tres
  ejercidas"*, so S7 and S15 were amended and T3 grew from one run to three. The fallback half of the
  same question was refused with three measured reasons: a scalar `session.model`, §V's ban on an
  invisible retry, and three free quotas spent to hide which provider answered.
- **L23 (2026-12-06)** — The shared-task collision T5 left open (L17) was opened as a design decision
  and closed the same day as a **declared gap**, on the human author's choice of the third of three
  options. Measured before deciding, not after: the four committed traces never share a task — `s1`
  is `t1`, `s2` `t2`, `s3` `t3`, `s4` `t4`, each with its own `created_at` — so the collision is
  reachable only by reusing `--task-id` across two live runs, and `traces.py:119-121` makes
  `session.task.created_at` a required field, so a producer that stopped asserting it would be a
  `trace_version` change, which S6 forbids.

  The two rejected options are recorded with their reasons, because a future reader will otherwise
  re-open them. **Making `Task.created_at` stop having to agree** — a declared exception in
  `graph.py`'s identity rule — would weaken the rule the graph rests on for a case the repository
  never produces, with no test but a synthetic one, and it could not be reviewed natively: every
  `START` of this branch is refused with `lenses-invalid` before a lineage exists (three lens
  selections tried, four, two and one). **A `--task-created-at` flag** on `record` would add command
  surface for a problem its user does not know they have, and without the flag the collision
  remains. So the item is a gap and not a silence: two live sessions of one task cannot be built
  together, the graph builder names the disagreement, and the closure record carries it by name.

  Nothing in the deliverable moved: `store/autopsy.rl` keeps its sha256
  `37a9dbc3dbf6ab036985bcbb3448669f36e402028a148f40528beb4d7fae164b`, and this entry carries no
  code, no test and no command. If shared tasks ever become a requirement, that is a change of model
  —`DESIGN.md` §1.2 plus the identity rule plus a rebuild— and it needs its own milestone, not the
  eve of a freeze.
- **L19 (2026-12-06)** — The human author's *"Corre Google."* produced T3's third trace and the three
  outcomes T3 asked to compare. One run of `gemini-3.5-flash` on the same prompt, session `s7`, caps
  12 / 40 000: 5 steps, 865 tokens, `x_stopped: logic_failure`, exit `0`. It was **written**, because
  T5 had already stopped the provider's identifier from reaching `call_id` — the trace carries `s7-tc1`
  and `s7-tc2`, the sanitizer says `{"version": 1, "sanitized": true}`, and `store/autopsy.rl` keeps
  its sha256. What it did is the third shape: it asked `read_document` for `doc_id: "refund-runbook"`
  — the document's **title**, not its id — the tool refused it as `invalid_tool`, and §V recorded the
  refusal as its own `tool_call` with `status: "error"` plus the restating `error` step, then aborted
  rather than retrying a logic failure. Its `model_call` carries an empty sidecar because the model's
  own text that turn was empty; `load_trace` accepts it, so "the model wrote nothing" is recorded as
  nothing instead of a stand-in. So the comparison is now: `groq` read both documents and decided,
  `openrouter` decided from the seeded passages without reading, and `google` was refused by the tool
  surface it guessed at. A joint build of the three still fails on `Task 't1'`, which is the open half
  L17 named and T5 narrowed rather than fixed.
- **L18 (2026-12-05)** — The independent verifier's two durable probes landed as `0c2a315`, and they
  close a gap S15 had only declared: `test_every_provider_row_sends_the_client_header_and_only_the_key`
  parametrizes the four `PROVIDERS` rows, so the `openai` row nobody exercises is at least proven to
  send the header and to carry the key in no other header or body, and
  `test_the_backend_the_record_command_uses_sends_the_client_header` pins the same through
  `LiveBackend.next_step`, the object `record` walks — a header added to `call_model` and lost on that
  path would fail there. Both are pins on behavior the base already had, so their RED is a mutation,
  as L11 established: with the `User-Agent` line removed from `call_model`, all six header tests fail
  (four parametrized rows plus two) and the file was restored with `git checkout --`. Test-only, no
  production line moved: `uv run pytest -q` is **336 passed** (was 331), and the assess of the
  candidate was medium with `reviewDue` false.
- **L17 (2026-12-05)** — T5 landed as `af39b7f` and the card heuristic no longer meets an identifier.
  The resolution taken is the one that leaves the wall alone: `record.assemble` now owns every
  `call_id` it writes — `<session_id>-tc<n>`, numbered in the order the steps are emitted, for a
  provider attempt and a local tool call alike — and translates `retry.retry_of`, `retry.call_id` and
  `error.of` through the same map, so `traces.py`'s resolution is untouched. That is the shape the
  committed traces already ship (`s1-tc1`, `s3-tc1`, `s3-tc2`), and the provider's bytes stop
  reaching the field at all, so `sanitize.py` was not touched and risk item 2 never applied. Three
  tests, each with a RED observed against the base module: the card-shaped id now writes
  `s5-tc1` where the base refused the document (`steps[3].call_id: personal-shaped value (card)`),
  `retry_of` names a recorded call where the base wrote `model-1a1`, and two sessions never emit the
  same id where the base emitted `model-1a1` twice. `uv run pytest -q` is **331 passed** (was 328).
  Two halves stay named rather than fixed. First, `agent.py:306` builds the loop's id and its
  malformed-step message embeds `tool call {call_id}`, so a digit-run id could still reach the
  sanitizer through `error_message` on a logic abort; `agent.py` is outside T5's surface and the
  repair belongs with whoever next owns that message. Second, two live traces still meet the
  `Task.created_at` disagreement, so what T5 proves is disjoint ids, not a joint build.
  Two corrections from the independent verifier of T2e are folded in here, because both were mine:
  the id is built in `agent.py`, not in `record.py` (which copies it verbatim), and the card rule
  matches **13 to 19** digits, not "13 or more" — measured, `12` no card, `13` yes, `19` yes, `20` no,
  `25` no, since the lookbehind and `(?!\d)` reject a longer run. The T3 record above says so now, and
  so does the producer's own docstring. Still open from that verifier and not acted on: its two
  durable probes for `tests/test_transport.py` covering all four provider rows and the `LiveBackend`
  path, which would close S7's "exercised by nobody" gap in a unit of their own.
- **L16 (2026-12-05)** — The human author chose **option 3** of the Google row, verbatim: *"Opción 3."*,
  after the three resolutions were put to them: leave the refusal as T3's result and move to T4, spend
  one more free-tier run on `gemini-3.5-flash-lite`, or open the card-pattern question as its own unit
  with its own tests. So T5 exists, T3 closes with **two traces and one documented refusal**, and the
  repair is neither a retry nor a quiet loosening: it starts from a measured cause (L15) and has to
  prove, with tests, that a provider whose call ids are long digit runs can produce a trace without the
  sanitizer's wall moving — or, if it moves, that the move is the smaller risk and says so.
- **L15 (2026-12-05)** — T3's pre-flight killed the first real run before it started, and the cause was
  mine, not a provider's: `call_model` sent `Authorization` and `Content-Type` and no `User-Agent`, so
  every request went out as `Python-urllib/3.12`. Groq's edge answers that agent with `403` and
  Cloudflare's `error code: 1010`; `403` is a member of `CONFIG_STATUSES`, so the Groq row of the closed
  table was unreachable — the run would have reported "a wrong key or an unserved model" for a request
  the provider refused to look at. Measured in one matrix, not inferred: default agent `403 1010`,
  `autopsy/0.1` `OK`, `curl/8.5.0` `OK`. The unit is one constant, one header and one test
  (`test_every_request_says_which_client_is_calling`), whose RED is the real wire:
  `assert 'Python-urllib/3.12' == 'autopsy/0.0.0'`, and `uv run pytest -q` after the fix is `328 passed`.
  The pre-flight also retired three model rows before they cost anything, and each was a real answer
  from the provider, not a guess: `gemini-2.5-flash` is *"no longer available to new users"* (the error
  names `gemini-3.5-flash-lite` as its replacement), `google/gemma-4-31b-it:free` is rate-limited
  upstream, and `scaledown/toolcall:free` refuses a request at all (`the toolcall model requires a
  non-empty 'tools' array`) — so the three exercised rows became `openai/gpt-oss-120b` (groq),
  `nvidia/nemotron-3.5-lightning:free` (openrouter) and `gemini-3.5-flash` (google). The keys never
  entered a file, a log line or this document: they live at Windows *Machine* scope, and each run read
  its own through one `powershell.exe` interop call into that process's environment only.
- **L14 (2026-12-05)** — The fresh review of the correction **closed approved**. Lineage
  `review-0717f9ec77d3c89f`, scoped by an explicit `baseRef` to the correction alone: 5 paths, 142
  changed lines, 3 lenses (risk, resilience, reliability), correction budget 71. The first pass found
  three more CRITICALs — all introduced by my own first correction, all right, and all of a kind worth
  naming: `R3-first-call-config-misrecorded` and `R4-first-call-refusal-misreported` because the new
  `except` turned *every* `LiveConfigError` into `impossible_state` with a message asserting a call
  that had already happened — false for the first request, which is exactly where a wrong key or an
  unserved model lands; and `R4-mkdir-outside-rollback` because I had lifted the `mkdir` above the
  `try`, so an unwritable output location escaped as a raw `OSError` and lost the `ProducerError`
  contract that promises nothing this run created is left behind. Both corrected in `ec25af0`, test
  first with the RED observed: the first turn keeps the configuration error the command reports
  accurately, and only a refusal after a turn answered becomes the logic failure §V records; the
  `mkdir` is back inside the rollback. 62 diff lines against 66 declared. The targeted validator then
  **approved** and the acknowledgement burned the authority: `native-approved-acknowledgement-completed`,
  delivery under ordinary repository policy. `uv run pytest -q` **327 passed, exit 0**; `autopsy verify`
  `equal`; `store/autopsy.rl` untouched.
  Carried as non-blocking advisories of this pass, for the next unit: `R3-first-call-unpinned` (the
  first-call branch is now pinned — that advisory describes the tree before `ec25af0`; what stays is
  the residual named in the code: a refusal on a retry within turn 1 still reads as a first call, and
  telling them apart needs `Turn` to carry an attempt or a step count), `R4-untracked-intermediate-parents`
  (`mkdir(parents=True)` leaves untracked intermediate ancestors when a later write fails), plus the 13
  advisories of L13 that this correction did not touch.
  Delivery: none. `S14` — commits stop on `feat/m7-live-path`; no push, no pull request, no merge. T3
  (three real runs, one per provider) is the next unit and it needs the human author's three keys.

- **L13 (2026-12-05)** — T2d went through native review and the review **escalated**. Lineage
  `review-d4240d4c8fca2229`: 10 paths, 3 427 changed lines, tier medium, four lenses, four reviewer runs,
  one provider refuter and one targeted validator. The reviewers raised three CRITICAL findings, all
  introduced by this unit and all real:
  **`R3-no-sidecar-write`** and **`R4-outdir-missing-on-early-abort`** are one defect named twice — I had
  made the output directory conditional on a sidecar, so the run that never got an answer (a timeout
  storm, a 400, an exhausted retry budget) assembled and sanitized a valid trace and then threw it away
  with `FileNotFoundError`, because `traces/live/` is git-ignored and absent in a fresh clone. That is
  the one run a forensic producer must not lose, and the finding is fair: I introduced it in
  `7d14576` while tidying an empty directory away.
  **`R1-midrun-config-escape`** (also `R3-midrun-config-error`, `R4-midrun-config-error`): a 401/403/404
  after turns had already answered left `call_model` as `LiveConfigError`, which is not a
  `BackendFailure`, so `run` recorded no step and no stop reason and the command printed "the live run
  never started" — false, and exactly the invisible attempt §V forbids. Both are corrected in `6e844cd`,
  test-first with the RED observed (`FileNotFoundError`, and `LiveConfigError` raised where a
  `LogicFailure` was required); the correction is 86 diff lines against the 90 declared.
  Then the **targeted validator rejected the correction** for all three findings and the authority moved
  to `escalated` / `native_stop_required`. That is recorded as what happened, not explained away: the
  validator's reasoning is not mine to summarise, the lineage is terminal until the maintainer inspects
  it, and no further lifecycle step was taken from here. The unit is therefore **not approved**, and the
  next move is the human's: inspect the lineage, or take the correction as a new candidate under a fresh
  review.
  The independent verifier (`gentle-ai-verify`, required because the assessment read the candidate high
  risk) returned **met** for S20, S21, S22, S23, S24, S25, S26, S1/S5/S11 and S2, independently
  reproduced both blockers and all four S26 mutations, and measured `autopsy verify` as `equal`. It also
  caught two honesty defects in my own claims, both now closed: `6e532bc`'s body says "(294 before)"
  where the verifier measured **292** at the parent — the number is unreconciled and stays named as
  unreconciled rather than defended, and the lesson is that a suite total is evidence only with the tree
  it was measured on; and the same body says the unreadable-header guard's mutation RED "is recorded in
  the test's docstring", which was false when committed, so the note is added here.
  Carried, not fixed, as non-blocking advisories of this pass (T2d is one bounded correction and these
  are not corrections): `R4-retry-after-unbounded` (a stated delay is slept in full with no ceiling),
  `R3-negative-timeout` / `R1-timeout-unvalidated` (`--timeout` accepts zero and negative values and dies
  with a traceback instead of exit 2), `R4-interrupt-loses-record` (nothing is on disk until the run ends,
  so an interrupt loses the record), `R3-history-shared-by-reference` (messages cross the seam by
  reference while the tools are deep-copied), `R2-002` / `R2-003` (two module docstrings that now describe
  an older surface), and the producer's refusal naming the wrapper key `text` rather than the sidecar
  file it refused. Also for T3, measured by the verifier and worth knowing before the first real run:
  `max_tokens` is sent as the whole remaining budget, which groq and google may refuse with a 400 (an
  abort on turn 1); an answer without `usage.total_tokens` is a `malformed_step`; reusing `--session-id`
  overwrites that session's sidecars; and a 402 is a logic failure, so the command exits 0 with the run's
  shape only in the trace.

- **L12 (2026-12-05)** — T2d landed in four commits and the producer is real. `16ba402` is the ignore and
  the loader pin; `6e532bc` is S21/S22/S25 inside the loop; `7d14576` is the assembly, the retrieval, the
  tool surface and the sanitized atomic write (`src/autopsy/record.py`, 639 lines); `4407d74` is
  `LiveBackend` and `python -m autopsy record`. `uv run pytest -q` reads **321 passed, exit 0** (291 at
  the start of this unit), `python -m autopsy --help` lists `record` beside the other three commands, and
  `store/autopsy.rl` was never touched — its sha256 is unchanged and `git diff` over `store/` is empty.
  Three decisions taken while landing it, each recorded here because a reader will otherwise re-litigate
  them in the code:
  (a) **`read_document` returns the document's text**, not a description of it — the first draft returned
  `"<doc_id>: N chunks"`, and a tool message the model cannot quote from is not a read. The record keeps
  the summary line at the head of that same string, so `result_summary` and what the model saw cannot
  drift apart.
  (b) **No run total is recorded.** `x_consumed_tokens` was written and then removed: the sanitizer
  redacts any *key* matching `token` (§4.5), so the number would have been stored as `[REDACTED]` — a
  false record of a measured count. The per-attempt `x_usage` on each `tool_call(model)` is what a reader
  sums, and `x_stopped` says how the run ended (S8).
  (c) **A capped run exits 0.** The command produced the trace it was asked for; the run's shape is
  `x_stopped` in the trace and named on stdout. A non-zero exit would report a command failure for a
  finished job, and §V's rule is that the record says what happened, not that the shell must agree.
  Declared unpinned, so a reader does not mistake silence for coverage: `--k` below 1 is refused (exit 2)
  and a missing corpus is a `CorpusError` (exit 1), both by construction rather than by a test; and the
  loop's `at` stamps are clamped by `record._not_before` when a declared `started_at` is later than the
  machine clock — identical instants are legal and a fabricated sequence is what S22 refuses.
  Not done here, on purpose: the `AGENTS.md` layout still does not list `agent.py`, `transport.py`,
  `paths.py`, `queries.py` **or** `record.py`, so adding one row would only move the inconsistency; T4
  owns that edit, once, with the M7 vocabulary settled. Not verified: no real provider was called — that
  is T3, and it needs the human author's three keys.

- **L11 (2026-12-05)** — The three T2c assertions that had no RED are faced by mutation, and one of
  them is dead. Method, identical for all three: take the implementation away in place, run the one
  test that pins it, restore, and confirm the tree is clean (`git.exe status --short` empty after
  each). (a) `agent.py` `"function": {"name": request.tool, ...}` → `request.tool.upper()`: `1 failed`,
  `FAILED tests/test_agent.py::test_the_assistant_entry_carries_the_tool_name_and_json_encoded_arguments`.
  Load-bearing. (b) `transport.py` `for name in LIVE_VARIABLES:` → `reversed(LIVE_VARIABLES)`:
  `1 failed`, `FAILED tests/test_transport.py::test_an_unknown_provider_names_its_offenders_in_the_declared_order`.
  Load-bearing. (c) `agent.py` `STOP_MAX_STEPS = "max_steps"` → `"max_step_count"`: **`1 passed`**,
  exit `0`. The assertion `STOP_REASONS == {STOP_FINISHED, STOP_MAX_STEPS, …}` builds both sides from
  the same constants, so it can only fail when two constants collapse into one value; it pins
  distinctness, never a word. A fourth mutation was run as a control on the classifier the same test
  table exercises — `_stop_reason_for` returning `STOP_LOGIC_FAILURE` unconditionally: `2 failed`
  (`test_every_stop_reason_is_one_of_the_declared_set`,
  `test_an_unretried_tool_failure_is_not_an_exhausted_retry`), which proves the table around the dead
  assertion is alive and the deadness is the one line. So (a) and (b) are kept and declared as
  regression pins; (c) is replaced by the literal closed set, and the same mutation now fails it
  (`1 failed`, S26). The words are pinned because T2d writes the stop reason into the trace, which is
  the moment a silent rename would start lying to a reader.

- **L10 (2026-12-03)** — T2b landed as `c4d75e5` and its review `review-da3d54265e58a309` closed
  **approved** with the authority burned. One CRITICAL: `http.client.HTTPException` inherits from
  neither `OSError` nor `URLError`, so a truncated chunked body or a garbage status line escaped
  `call_model` and killed the run with no step and no stop reason — the one outcome the module's own
  docstring promises cannot happen. Two non-blocking findings named defects on the same lines and were
  closed by the same correction (`7075ceb`), because leaving them would have been indefensible: HTTP 408
  and 425 are retryable and were classified as logic failures, and provider-controlled error text reached
  `error_message` unredacted, so an endpoint reflecting the bearer would have written the credential into
  a trace (§2 VI). Those three are closed by `7075ceb`; ten remain and are carried to T2c:
  `R1-assistant-serialize-escape`, `R2-003`, `R3-serialize-escape` and `R4-serialize-escape-kept-open` are
  one defect named four times from three lenses — the `json.dumps` in `_assistant_message` runs outside
  any failure handling, so an argument JSON cannot encode escapes `run()` with no step and no stop
  reason; `R3-tools-surface-shared` (the tool surface crosses the seam by reference while the messages
  are copied); `R3-wire-shape-unproved` (the assistant entry's function name and JSON-encoded arguments
  are still unasserted); `R4-per-read-timeout-only` (the `urlopen` timeout is per socket operation, not
  an end-to-end bound, and the message claims otherwise); `R4-retry-after-discarded` (a 429's
  `Retry-After` never reaches the loop's backoff); and `R2-002` (`LIVE_VARIABLES` is declared and never
  used).
- **L9 (2026-12-03)** — T2a landed as `14bb389` (the seam of S16 and the reasons of S17) and its review
  `review-634c1537a903f576` closed **approved** with the authority burned, in one runner call: 250 lines,
  4 lenses, 4 reviewer runs plus one validator. Six advisories from the previous pass are retired by it.
  Eight new advisories arrived and are carried into T2b/T2c rather than fixed here. Two of them matter
  for the live run: **`R4-request-growth`** — every attempt now carries the whole accumulated
  conversation, the history grows with no truncation tied to any budget, and a context-window overflow
  would reach the loop as a transient failure, burning the retry budget on a deterministic size
  failure; **`R3-serialize-escape`** and **`R4-seam-json-serialization`** — `_assistant_message`
  serializes tool arguments outside the failure handling, so a value JSON cannot encode escapes `run()`
  with no step and no stop reason. The rest are named in the receipt: `R2-002` (stop reasons are still
  literals, the closed set only validates at runtime), `R2-003` (a dead local in the test),
  `R3-seed-persistence-unproved` (no test proves the seed conversation survives past the first turn),
  `R3-wire-shape-unproved` (the assistant entry's function name and JSON-encoded arguments are not
  asserted) and `R2-001`, the contradiction in this document that the previous line records.
- **L8 (2026-12-03)** — The T1 unit went through native review twice and both passes found real defects.
  Lineage `review-ba4a3101b6435387` (4 lenses, tier medium, 582 lines) accepted the unit for review and
  its refuter returned three CRITICAL findings: the step cap was not enforced inside the retry loop (a
  cap of 12 could end with 19 rows and a cap of 1 with 8), and a tool failure escaped `run()` with no
  step and no stop reason. Both were mine and both are the failure §V exists to prevent, so they were
  corrected test-first in `2d77870`. The targeted-validator slot that follows a correction then could
  not be submitted at all: the relay rejected the provider's own binding three times as
  `capture-binding-rejected / collectBinding is missing or stale`, with a reconstructed object, with the
  exact string, and with its newlines escaped. That slot is a relay defect, not a provider one; nothing
  was invented to get past it and no verdict was authored by the agent.
  The human author then chose a **fresh review of the corrected tree**
  (`review-cba59765e7ee508d`, 693 lines, 4 lenses), which the entry rule permits because it is a new
  target, not ambient recovery. Its refuter found three more, all introduced by the first correction:
  the retry step was recorded before the call it announces (an invented retry, reachable with the
  production caps), and `backoff_ms` was written into the record while nothing ever waited. Corrected in
  `8420700` with the retry recorded only when the retry and its attempt fit the cap, and with an
  injectable `sleep` that really waits. Resumed with the native runner (`gentle_review_run` by
  `lineageId`, which drives the validator slot without any hand-made binding): **approved**, and the
  acknowledgement burned the authority. `uv run pytest -q` 243 passed, exit 0.
  Eight non-blocking advisories came out of that pass and are carried into T2 rather than fixed here.
  Two of them change T2's design and are binding: **R4-seam-drops-messages** — the `Backend` protocol
  receives only a `Turn`, so tool results never cross the seam and a live backend cannot answer the
  model's request; §3 names the seam `next_step(messages, tools)` and the correction belongs to the unit
  that first needs it, with its own tests. **R2-003** — `Reply.text` is never recorded, so trace assembly
  cannot recover what the model said. The rest are named in the review receipt: `R2-001` and
  `R3-stop-reasons-unused` (the declared `STOP_REASONS` set is never used to validate anything),
  `R2-002` and `R4-tool-stop-reason` (a tool's transient failure reports an exhausted retry budget that
  never ran), `R3-storm-test-underasserts` (the storm test does not check that each retry names a call
  that really happened), and `R3-t1-row-missing-import-proof` — that last one is a bookkeeping defect of
  this document: T1's row promised an import-isolation test and none was written, and L7 did not record
  the omission. It is closed by T2b, which carries that test (advisory `R2-001` of the T2a pass caught this
  document contradicting its own amendment about which unit owns it).
- **L7 (2026-12-03)** — T1 landed as `c073643` and **deviates from its own row**: the row asked for a
  `ReplayBackend` reference implementation, and none was written. The seam is proven by the `Backend`
  protocol plus a scripted backend in the tests, which exercises the loop against the failure shapes
  `s3` and `s4` commit; a replay backend that nothing consumes would be a stub claiming an
  implementation it does not have, and its mapping from a trace's steps to `Reply`/`ToolRequest` is
  itself a design decision that belongs with whatever first needs it. The second implementation of §3
  therefore still does not exist as a backend, and that stays declared rather than papered over with
  an unused class. Also settled while implementing: `max_steps` counts **recorded steps**, not turns,
  because `Session.step_count` reports what a reader will count; the step-cap test was changed from
  `max_steps=2` to `max_steps=4` for that reason and its assertions were not weakened.
- **L6 (2026-12-03)** — Free tiers are third-party processors of the input text. The corpus is
  synthetic (`corpus/refunds.md`, `corpus/shipping-faq.md`), so no personal datum leaves the machine and
  §VI is not at risk; that a free tier may retain inputs is declared next to the optional route in
  `README.md`, not hidden. Keys live in the environment of the run that uses them: one shell per
  provider, never a file, never a log line, never an error message.
