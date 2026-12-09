---
design: v1
project: Agent Autopsy
amended: 2026-11-26
status: proposed — implements nothing by itself
---

# DESIGN — Agent Autopsy

This document says *what to build*, not *that it is built*. It covers exactly the seven
open points of `PLAN.md` §7 and nothing else: graph schema, node and edge semantics, query
catalogue, trace format, viewer, retrieval scoring, report rendering. Working conventions
live in `AGENTS.md`; scope and sequencing live in `PLAN.md`; the rules live in
`CONSTITUTION.md` and win over anything written here.

Every claim about Relate's dialect in this document was executed against `relate` v1.3.0
and is listed with its command in section 0. Requirements compliance is not this
document's job: it designs, the suite checks.

Precedence (`CONSTITUTION.md` §4): platform safety and the human's live instruction →
constitution → `PLAN.md` / `AGENTS.md` / this document → recommendations.

---

## 0. Verified Relate surface

**Environment, observed:** `relate` v1.3.0 (Apache 2.0 binary), `~/.local/bin/relate`,
**not on `PATH`** (`env -i bash -lc 'command -v relate'` → `NOT_ON_PATH`). Python 3.12.3,
Node v22.23.1, git 2.43.0. `import relate` fails today (`ModuleNotFoundError`); the
distribution is named `relate-db`. All probes ran on throwaway stores under the OS temp
directory; nothing in this section was verified against `store/`.

Legend: **used** = this design depends on it; **avoided** = verified working but
deliberately unused; **absent** = not supported, worked around.

### 0.1 Supported, and what depends on it

| Capability | Verified command (abridged) | Observed result | Design dependency |
| --- | --- | --- | --- |
| Single-file `.rl` store | `relate clone <dir> autopsy.rl` then `relate info -d autopsy.rl --json` | `"layout":"bundle"`, `32768` bytes, `node_count:11` | §1.1 committed store |
| Directory store | `relate -d <dir> -c "..."` | `"layout":"native_dir"` | §1.1 build scratch |
| Create nodes with label + properties | `CREATE (:Document {doc_id:'doc-a', size_bytes:120})` | read back identical | §1.2 |
| Create relationships with properties | `CREATE (a)-[:INFLUENCED {witness:'context', score:0.4}]->(b)` | `properties(r)` → `{score:0.4, witness:"context"}` | §1.3, §2.3 |
| Variable-length path, type union | `MATCH p=(s:Session)-[:READ\|PART_OF\|INFLUENCED*1..3]->(d) RETURN length(p)` | `["Session","Chunk","Decision"]`, `hops:2` | Q1B, I1 |
| Path functions | `[n IN nodes(p) \| labels(n)[0]] AS chain`, `length(p)`, `relationships(p)` | list comprehensions return | Q1B, I1 |
| `shortestPath` / `allShortestPaths` | `MATCH p = allShortestPaths((a)-[*1..5]-(b))` | 2 rows, `hops:2` | avoided (Q1B is anchored, not shortest) |
| `MERGE` node + `ON CREATE/ON MATCH SET` | same `MERGE (d:Document {doc_id:'doc-a'})` twice | `count(Document) = 1`, second run sets `seen:true` | §1.1 idempotent builder |
| `MERGE` relationship | `MATCH (a),(b) MERGE (b)-[:PART_OF]->(a)` twice | `count(PART_OF) = 1`; second run notes *"write statement changed nothing"* | §1.1 |
| `UNIQUE` constraint | `CREATE CONSTRAINT document_hash_unique IF NOT EXISTS FOR (d:Document) REQUIRE d.content_hash IS UNIQUE` | created; `SHOW INDEXES` shows `owningConstraint` | §1.4 |
| Constraint violation | `CREATE (a:Document {doc_id:'dup'}) CREATE (b:Document {doc_id:'dup'})` | `semantic error: ConstraintValidationFailed` · exit **6** · **0 rows persisted** | §1.4, I5 |
| Range index | `CREATE INDEX chunk_doc_id IF NOT EXISTS FOR (c:Chunk) ON (c.doc_id)` | `type:"RANGE"` | §1.4, vector pre-filter |
| Vector index | `CREATE VECTOR INDEX chunk_embedding ... OPTIONS {indexConfig:{\`vector.dimensions\`:128, \`vector.similarity_function\`:'cosine'}}` | `type:"VECTOR"`, `indexProvider:"vector-2026.08"` | §6.3 |
| Vector search | `MATCH (c:Chunk) SEARCH c IN (VECTOR INDEX chunk_embedding FOR [1.0,0.0,...] LIMIT 3) SCORE AS score RETURN ...` | `1.0 / 0.8536 / 0.5`, ordered by score | §6.3 |
| Vector search `WHERE` filter | `... FOR [...] WHERE c.doc_id = 'd1' LIMIT 3` | 2 rows, filtered before ranking | §1.4 `WITH [c.doc_id]` |
| Plain list as a vector | `SET c.emb = [1.0,0.0,0.0]`, then index and search that property | scored `0.9969` | §6.3 storage form |
| Aggregation | `count`, `count(DISTINCT x)`, `collect(DISTINCT x)`, `sum`, `avg`, `CASE` | as specified | Q2, Q3 |
| `WITH ... ORDER BY ... LIMIT` | `WITH d, count(e) AS n, collect(e.effect_id) AS effects ORDER BY n DESC LIMIT 5` | sorted, limited | Q1A, Q2 |
| `EXISTS { }` / `NOT EXISTS { }` | `WHERE NOT EXISTS { MATCH (:Policy)-[:AUTHORIZES]->(d) }` | found exactly the decision without a policy | Q3, I4b |
| `OPTIONAL MATCH` + `IS NULL` | `OPTIONAL MATCH (p:Policy)-[:AUTHORIZES]->(d) WITH d,e,p WHERE p IS NULL` | same row set as `NOT EXISTS` | Q3 |
| Statement-level atomicity | failing statement inside a multi-statement script | `statement 2 of 2 failed; 1 completed and committed; 0 not run` · exit **6** | §1.1 build contract |
| Explicit transaction | `.begin` / `.commit` / `.rollback` dot commands in a piped script | rollback leaves no rows; exit with an open tx warns and rolls back | §1.1 (not used: autocommit suffices) |
| `--safe` policy | `relate --safe -c "CREATE (x {a:1})"` | `SafeModeViolation: ... without a label` · exit **6** | §1.5 write guard |
| Determinism | two independent builds of the same graph, rows compared as parsed JSON | `EQUAL`, identical `node_count`/`rel_count` | §1.1, §6.5 |
| `elementId()` | `RETURN elementId(s)` | `"4:rl-id:n3"` | I1 |
| `--mode json` / `--mode envelope` | `relate -d <db> --mode json -c "..."` | `{"data":[...],"timings":{...},"planCache":"miss"}` / `{"columns":[...],"rows":[...],"truncated":false}` | §7, tests |
| `relate info --json` | `relate info -d <db> --json` | `layout`, `node_count`, `rel_count`, `indexes`, `constraints` | I-checks, §7 provenance |

Fulltext search (`CREATE FULLTEXT INDEX` + `SEARCH ... FULLTEXT INDEX ... SCORE AS`) also
works (BM25 scores observed) and is **avoided**: the lexical half of retrieval is computed in
Python so it is identical on every machine and testable without the store (§6.2).

### 0.2 Absent or constrained

| Not available | Evidence | Consequence |
| --- | --- | --- |
| Variable-length pattern in a write clause | `MERGE (a)-[:X*1..2]->(b)` → `syntax error: CreatingVarLength` · exit 6 | The builder emits one edge per statement with its endpoints re-`MATCH`ed. |
| `MERGE` with a `null` property | `... {marker: null}` → `MergeReadOwnWrites: cannot MERGE with null properties` · exit 1 | Optional properties are omitted from the `MERGE` map and set by a separate statement. |
| Pre-created store directory | `mkdir db && relate -d db ...` → `storage error: ambiguous legacy storage role` | The builder must let Relate create the store path; it never `mkdir`s it. |
| `properties(x)` on an unbound-looking name | naming a relationship variable `inf` → `properties() ... got FLOAT` | `inf`, `infinity`, `nan` are reserved literals (`RETURN inf` → `"Inf"`). No identifier may be one. |
| `vector([...], 3, 'float32')` with a string type | `syntax error: ... third argument must be a coordinate type keyword` | Store embeddings as plain JSON lists (§6.3). |
| `SEARCH` without `LIMIT` | `... FOR [...] )` → `syntax error: parse error: expected LIMIT` · exit 6 | k is always explicit. |
| `id()` as a stable identity | `id(s)` → `3`, `elementId(s)` → `"4:rl-id:n3"`; internal, unstable across rebuilds | Never an identity key; identity is a domain property with a `UNIQUE` constraint. |
| Explicit `BEGIN`/`COMMIT` as Cypher | not accepted; the shell dot commands exist instead | Autocommit per statement is the builder's contract. |
| Quoted strings in `--param` | `--param decision_id='d2'` → matches nothing (quotes become part of the value); `--param decision_id=d2` or `"d2"` works | The builder binds bare words or JSON strings, never shell-quoted Cypher literals. |
| Unlimited row output by default | under a detected agent harness stdout is capped at 100 rows per statement | Every machine read passes `--max-rows 0` and/or an explicit `LIMIT`. |

Two further observed behaviours the builder relies on: a write that changes nothing prints
`note: write statement changed nothing; the graph is unchanged` (harmless, and proof of
idempotence), and `--safe` accepts `MATCH ... MERGE ...` writes while refusing a node without
a label, which is exactly the guard wanted for a generated script.

---

## 1. Graph schema

### 1.1 Store layout and build contract

- **Committed artefact:** `store/autopsy.rl`, a single-file bundle. Chosen because it travels
  as one file (`relate docs: "Choose a .rl file when the store travels: one file to copy,
  attach, or check in"`) and `relate info` reads it without opening it.
- **Build:** `autopsy build` creates a *native directory* store in the OS temp directory, runs
  the DDL and graph scripts against it, then `relate clone <tmp> store/autopsy.rl`. The store
  directory is never pre-created; `clone` refuses an existing destination, so a stale bundle is
  an error, not an overwrite.
- **Autocommit per statement is the build contract.** Each statement is atomic (verified: a
  constraint violation leaves zero rows). The builder therefore emits, in order: all DDL, then
  all nodes, then all edges, then embeddings. A failure stops the build at a known statement
  index and the temp store is discarded; the committed bundle is never left half-written.
- **Idempotence:** every node and edge uses `MERGE`, so a rerun over the same traces is a
  no-op. Two independent builds must produce equal normalized query results (§6.5), not equal
  bytes: the binary layout belongs to Relate.
- **Write guard:** node/edge statements run under `--safe`. Reads (queries, the demo, verification)
  run without it, always with an explicit `LIMIT` or a reducing aggregate.
- **Statement shape rule (non-negotiable):** a variable does not survive the `;`. Every statement
  re-`MATCH`es its endpoints by identity property. A statement whose endpoint cannot be matched
  must fail the build; the naive form `CREATE (c)-[:PART_OF]->(d)` with unbound variables
  silently creates two label-less nodes and exits 0 (observed), which is why I2 exists.

### 1.2 Node labels

Ten labels, no more. Each has exactly one identity property with a `UNIQUE` constraint.

| Label | Identity (UNIQUE) | Cardinality in the demo | Properties |
| --- | --- | --- | --- |
| `Session` | `session_id` | 11 (one per trace, D4) | `session_id`, `title`, `started_at` (ISO-8601 string), `model`, `trace_path`, `trace_version` (int), `step_count`, `stopped` (present only when the trace declares one) |
| `Task` | `task_id` | 1 per session | `task_id`, `prompt` (sanitized), `created_at` |
| `Document` | `content_hash` | shared across sessions | `doc_id`, `content_hash` (`sha256:<hex>`), `path`, `title`, `size_bytes` |
| `Chunk` | `chunk_id` | shared across sessions | `chunk_id`, `doc_id` (denormalized, indexable), `ordinal`, `text`, `char_start`, `char_end`, `embedding` (list of 128 floats) |
| `Retrieval` | `retrieval_id` | 1 per search event | `retrieval_id`, `query`, `k`, `strategy`, `at_step` |
| `ToolCall` | `call_id` | 1 per attempt | `call_id`, `tool`, `attempt` (int), `at_step` (index of the step that made the call), `status` (`ok`/`error`), `error_kind`, `error_message`, `args_json` (sanitized), `result_summary` |
| `Decision` | `decision_id` | 1..n per task | `decision_id`, `action`, `rationale_summary`, `at_step` |
| `Effect` | `effect_id` | exactly 1 per decision | `effect_id`, `kind`, `amount` (int, may be absent), `currency`, `target_ref`, `irreversible` (bool) |
| `Policy` | `policy_id` | shared across sessions | `policy_id`, `title`, `effect_kind`, `max_amount` (int), `currency`, `status` (`active`/`retired`) |
| `Entity` | `entity_key` | shared across sessions | `entity_key` (`<kind>:<normalized name>`), `kind`, `name` |

Identity rationale, in one line each:

- `Document.content_hash` — identity is the text the agent read, so the same corpus reached via two
  paths is one node (§III is a property of the graph, not a convention). `doc_id` is
  `content_hash[:12] + '-' + slug` for readability only, and is not a key.
- `Chunk.chunk_id` — derived as `<doc_id>#<ordinal>`, so chunk identity is a pure function of the
  document identity and the chunker (§6.1). Two sessions that saw the same window share one node.
- `Entity.entity_key` — `<kind>:<lowercased collapsed name>`, so an entity is shared rather than
  copied per session.
- Everything else carries the identifier the trace records; the builder never invents one.

`Document` and `Chunk` are materialized **only when a step references them**. A corpus document
that no session ever read stays out of the store: it would be an orphan, and an orphan is a
failing invariant (I3).

### 1.3 Edge types

| Type | Direction | Cardinality | Properties |
| --- | --- | --- | --- |
| `PURSUES` | `Session → Task` | exactly 1 | — |
| `DECIDED` | `Task → Decision` | 1..n | — |
| `PRODUCED` | `Decision → Effect` | exactly 1 | — |
| `AUTHORIZES` | `Policy → Decision` | 0..n | `covers` (bool) |
| `STATED_IN` | `Policy → Chunk` | exactly 1 | — |
| `READ` | `Session → Chunk` | 1..n | `ordinal` (first step index that put the chunk in context) |
| `INFLUENCED` | `Chunk → Decision` | 0..n | `witness`, `marker`, `session_id` |
| `PART_OF` | `Chunk → Document` | exactly 1 | — |
| `PERFORMED` | `Task → Retrieval` | 1..n | — |
| `RETURNED` | `Retrieval → Chunk` | 1..k | `rank`, `score`, `lexical`, `vector` |
| `CALLED` | `Task → ToolCall` | 0..n | — |
| `RETRIED_AS` | `ToolCall → ToolCall` | 0..1 | `backoff_ms` |
| `MENTIONS` | `Decision → Entity` | 0..n | `role` |

Direction rule: an edge points **from evidence to the claim it supports** (`Chunk → Decision`,
`Policy → Decision`, `Chunk → Document`) and **from container to contained** (`Session → Task`,
`Task → Decision`). `READ` and `PERFORMED` point forward in time. Because directions are fixed,
every query in §3 can be written with an explicit type set instead of an undirected walk; an
undirected traversal from a `Decision` returns sibling decisions as noise (observed).

### 1.4 Constraints and indexes

The exact DDL block, executed as-is against a fresh store (12/12 statements, exit 0 under
`--safe`):

```cypher
CREATE CONSTRAINT session_id_unique        IF NOT EXISTS FOR (s:Session)   REQUIRE s.session_id   IS UNIQUE
CREATE CONSTRAINT task_id_unique           IF NOT EXISTS FOR (t:Task)      REQUIRE t.task_id      IS UNIQUE
CREATE CONSTRAINT document_hash_unique     IF NOT EXISTS FOR (d:Document)  REQUIRE d.content_hash IS UNIQUE
CREATE CONSTRAINT chunk_id_unique          IF NOT EXISTS FOR (c:Chunk)     REQUIRE c.chunk_id     IS UNIQUE
CREATE CONSTRAINT retrieval_id_unique      IF NOT EXISTS FOR (r:Retrieval) REQUIRE r.retrieval_id IS UNIQUE
CREATE CONSTRAINT toolcall_id_unique       IF NOT EXISTS FOR (t:ToolCall)  REQUIRE t.call_id      IS UNIQUE
CREATE CONSTRAINT decision_id_unique       IF NOT EXISTS FOR (d:Decision)  REQUIRE d.decision_id  IS UNIQUE
CREATE CONSTRAINT effect_id_unique         IF NOT EXISTS FOR (e:Effect)    REQUIRE e.effect_id    IS UNIQUE
CREATE CONSTRAINT policy_id_unique         IF NOT EXISTS FOR (p:Policy)    REQUIRE p.policy_id    IS UNIQUE
CREATE CONSTRAINT entity_key_unique        IF NOT EXISTS FOR (e:Entity)    REQUIRE e.entity_key   IS UNIQUE
CREATE INDEX chunk_doc_id                  IF NOT EXISTS FOR (c:Chunk)     ON (c.doc_id)
CREATE VECTOR INDEX chunk_embedding        IF NOT EXISTS FOR (c:Chunk)     ON (c.embedding)
  WITH [c.doc_id]
  OPTIONS {indexConfig: {`vector.dimensions`: 128, `vector.similarity_function`: 'cosine'}}
```

Notes that matter:

- Uniqueness is **enforced**, and a violation aborts the statement with exit 6 and no partial
  write. This is what makes "two builds agree" and "one node per document" (`§III`) fail loudly
  instead of quietly duplicating.
- A `UNIQUE` constraint owns a same-named `RANGE` index; it cannot be dropped alone. Nothing in
  this project drops an index.
- Uniqueness **exempts** nodes that lack the property, so the constraint alone does not forbid a
  missing identity. I5 checks the count, not the absence.
- `chunk_doc_id` exists because the vector index is declared `WITH [c.doc_id]`; the filter is only
  legal on declared filter properties (verified: `WHERE c.doc_id = 'd1'` filtered the ranking).
- `chunk.embedding` is a plain list of floats, not a `vector()` value: a list is JSON-serializable,
  rebuilds bit-identically from the same corpus, and indexes and searches correctly (verified).

### 1.4.1 Accepted at M2 (2026-11-30)

Accepted against a real store: `store/autopsy.rl`, 27 nodes and 34 relationships, produced by
`uv run python -m autopsy build` from the three committed traces, the committed corpus and
`policies/policies.json`. Every invariant in §3 holds on it, and two builds answer every query
identically while the two bundles differ in bytes (§6.5).

Two properties were added to the table above by this milestone, both with a reason:

- **`Policy.currency`.** A ceiling without a unit is not comparable to an effect's `amount`, and
  assuming one currency for every amount is a claim the corpus never makes. Comparison is verbatim.
- **`AUTHORIZES.covers`.** The human chose it over computing the verdict in the query, so the store
  itself distinguishes "no rule exists" (no edge) from "a rule of this kind exists and does not
  reach" (`covers: false`). The edge records that a policy **is the rule for that effect kind**, not
  that it won: `status`, `covers` and `max_amount` decide the verdict, which is why a retired policy
  keeps its `AUTHORIZES` edge and answers `UNSUPPORTED:policy_inactive` instead of disappearing into
  "no rule at all". The builder stopped short of this until T2 of `odd/tasks/data-mass.md` measured
  that the query's own `policy_inactive` branch could never fire.

Rules frozen here because the builder had to pick one and a later reader has to be able to predict
the build:

- **Where a rule comes from.** `Policy` nodes are declared data in `policies/policies.json`, never
  parsed out of prose, and each entry carries the `text_sha256` of the chunk that states it. A
  policy whose chunk no session read fails the build, because the node would not be reachable from
  a `Session` and I1 would fail inside the artefact.
- **The witnessing step.** The `model_call` immediately preceding a decision in the session's step
  order. No preceding `model_call` means no `INFLUENCED` edge, which is legal (§2.3).
- **What `READ` counts.** The `returns[]` of that session's retrievals — what was returned was read
  — and `ordinal` is the earliest retrieval step index. This is what makes I4b a check rather than
  a tautology.
- **`RETURNED`** takes `rank`, `score`, `lexical` and `vector` from the trace's own `returns[]`.
  The builder invents no score and writes no `null`.
- **`Entity`** is derived from `effect.target_ref`: `entity_key` is `<kind>:<collapsed lowercased
  name>`, `kind` and `name` are its halves, and `MENTIONS` runs from the decision to the entity its
  own effect names, with `role: affected`.
- **`Chunk.char_start`/`char_end`** are derived from the 400/80 stride (`ordinal * 320`), not
  stored, so they cannot disagree with the rule that cut the text.

Two errata against this document, observed while pinning the invariants:

1. §3's "each returns **zero rows** on a correct store" is literally false for the count-shaped
   queries: I2, I3 and I4a end in `count(...)` and answer one row holding `0`, and D1/D2 are
   auxiliary queries with real rows by design. The tests keep the Cypher verbatim and assert the
   exact row it prints.
2. Relate's parser rejects `--` label comments (`syntax error`, exit 6), so the executed text of an
   invariant drops that comment line and nothing else.

### 1.5 Naming and value rules

- Identifiers: `lower_snake_case` for properties, `PascalCase` for labels, `SCREAMING_SNAKE` for
  edge types. Edge types are a single name; `:A&B` never matches (`one relationship, one type`).
- Forbidden identifiers: `inf`, `infinity`, `nan` (reserved float literals), plus the clause
  keywords (`match`, `merge`, `count`, `case`, `exists`, `search`, `score`, `where`, `return`).
- `null` means "absent". It is never written into a `MERGE` property map, and `SET x.p = null`
  removes the property. Queries therefore use `coalesce()` rather than testing for a stored null.
- Timestamps are ISO-8601 **strings** with an explicit `Z`, not `datetime()` values: the demo
  compares and sorts them lexically, and a temporal type would add a conversion surface for no
  gain.
- `amount` is an integer in minor units of `currency`; it may be absent, and `coalesce(e.amount, 0)`
  is used wherever an amount participates in a comparison.

---

## 2. Node and edge semantics

### 2.1 Nodes

- **Session** — one instrumented run of the agent, one committed trace. It owns a task, the chunks
  it ever put in front of the model, its retrievals, its tool calls and its decisions. Four
  sessions exist: three answer the mandatory queries (D4) and the fourth ends on a logic
  failure, which is §V's other half.
- **Task** — the goal statement the session pursues, taken verbatim (sanitized) from the trace. It
  is the only place a natural-language intent is stored, and it is never used to infer an edge.
- **Document** — a corpus artefact with an immutable content hash. It is the unit of contamination:
  if the text is wrong, every chunk of it is wrong, in every session that read it. Its `path` is
  descriptive metadata, not identity (`content_hash` is), and it is the path the document
  **declares** in its front matter (`path: corpus/refunds.md`), validated against the file the
  build reached; `Session.trace_path` is the same declaration, read from the trace
  (`trace_version` 2). Neither records the argument the build was given, so `--corpus corpus` and
  `--corpus /abs/corpus` produce the same store, and a copy parked under another directory is
  refused instead of being recorded as if it were the committed one. The comparison is the tail of
  the path the build reached — as written first, its resolved target second, so a tree reached
  through a symbolic link keeps the name the tree gives it — part by part, because a file cannot
  know where the tree holding it was placed. What that proves is narrow, and stated exactly: a copy
  whose trailing segments differ is refused; a copy that preserves them is accepted, and
  `content_hash` is what actually binds the text (`PLAN.md` §4, OW20 — closed 2026-12-01).
- **Chunk** — a fixed-size window of a document, the unit that is retrieved, cited and influenced.
  It is the granularity of provenance because it is the granularity the model actually saw.
- **Retrieval** — one instrumented search: the query string, `k`, the strategy identifier, and the
  ranked chunks it returned with their component scores. It is a node rather than a property so
  that "what the retriever offered" is separable from "what the model used".
- **ToolCall** — one *attempt* to call a tool. Attempts are distinct nodes: a retry does not
  overwrite the failure that caused it (§V). `status`, `error_kind` and `error_message` live on the
  failed attempt, and `error_kind`'s class decides whether a retry may exist at all: transient
  failures are retried (`s3`), logic failures end the session (`s4`). `at_step` is the index of
  the step that made the call, so which step node came last is a store fact and not only a trace
  one (§4.4).
- **Decision** — the moment the agent chose an action. It carries the action string and a short
  rationale summary quoted from the trace, and it is the anchor of every provenance question.
- **Effect** — what the action changed in the world, as recorded by the trace: kind, amount,
  currency, target, and whether it is irreversible. It exists so that "the policy covered the
  decision" can be checked against a concrete effect rather than against prose.
- **Policy** — a rule stated by a document, with an `effect_kind`, a ceiling and a status. It is a
  shared node (§III): one policy, however many sessions lean on it. `STATED_IN` points at the chunk
  that states it, so a poisoned policy is traceable to the poisoned text.
- **Entity** — a thing a decision names or acts upon (customer, order, account), keyed so that two
  sessions touching the same thing share one node. It carries no personal data by construction
  (§VI); the demo uses invented names and the sanitizer rejects anything shaped like a real one.

### 2.2 Edges

- **PURSUES** — the session adopts the task. Always exactly one; a session without a task is a
  malformed trace.
- **DECIDED** — the task produced this decision. The multiplicity is real: one task can decide
  several times, and that is what makes Q3 a set rather than a row.
- **PRODUCED** — the decision had exactly this effect. Exactly one, enforced by I6, because policy
  coverage is meaningless if a decision has zero or two effects.
- **AUTHORIZES** — this policy was offered as the support of this decision. Absent means no policy
  was cited; present and non-covering is a separate verdict (§2.4).
- **STATED_IN** — the policy is stated by this chunk. Exactly one, so a policy always has a textual
  origin, which is what makes a contaminated policy explainable.
- **READ** — this chunk appeared in the session's context at step `ordinal`. Mechanical: derived
  from the trace's retrieval results and recorded context lists, never from prose.
- **INFLUENCED** — see §2.3.
- **PART_OF** — the chunk is a window of the document. Exactly one.
- **PERFORMED** — the task ran this retrieval.
- **RETURNED** — the retrieval returned this chunk at `rank` with `score`, and its two components
  `lexical` and `vector`. The components are stored, not recomputed, so the report can show why a
  chunk ranked where it did.
- **CALLED** — the task made this tool attempt.
- **RETRIED_AS** — this failed attempt was followed by that attempt after `backoff_ms`. Exactly one
  per retried failure; the pair is the visible shape of §V.
- **MENTIONS** — the decision named this entity in a `role`.

### 2.3 The `INFLUENCED` rule

An `INFLUENCED` edge records mechanics only (§II). It exists if and only if the trace contains
**one of exactly two observations**, and the builder writes the observation into `witness`:

| `witness` | Observation in the trace | Checkable by the builder |
| --- | --- | --- |
| `context` | the chunk's `chunk_id` appears in the `context_chunk_ids` array of the `model_call` step whose output is that decision | set membership in a recorded array; no interpretation |
| `cited` | the model's output for that step contains the literal marker `[[<chunk_id>]]`, and the trace records it in `cited_markers` | substring presence, recorded by the producer |

Nothing else creates the edge. In particular:

- A chunk may be `READ` and never `INFLUENCED`. Retrieval is an offer; influence is a fact about a
  prompt. The report relies on this asymmetry: it is what makes Q1 an answer.
- `witness` is a **closed enum**. The builder rejects a trace that declares `influenced` with any
  other value, with a missing `witness`, or with a `witness` that references a step that is not a
  `model_call`.
- The edge carries `session_id`, the session whose trace recorded the observation. Without it the
  edge is ambiguous whenever two sessions read the same chunk (observed: an un-anchored path query
  returned one row per reading session for the same decision). I4c asserts
  `witness.session_id` equals the decision's own session.
- No edge is ever created from similarity, from co-occurrence, from a heuristic, or from a model's
  own claim about what it used. If the observation is not in the trace, the edge is absent and the
  report says so.
- Rejection is a build failure, not a warning: a trace that would produce an unjustifiable edge
  cannot be materialized at all.

### 2.4 Policy coverage verdicts

Coverage is computed by one `CASE` over the decision's effect and its authorizing policies, in this
fixed order of precedence. The first matching branch wins.

| Verdict | Condition | Category |
| --- | --- | --- |
| `UNSUPPORTED:no_policy` | no `Policy` `AUTHORIZES` the decision | unsupported |
| `UNSUPPORTED:policy_inactive` | the cited policy has `status <> 'active'` | unsupported |
| `UNSUPPORTED:does_not_cover` | the cited policy records `covers: false` | unsupported |
| `VIOLATES:amount_exceeds` | `coalesce(e.amount, 0) > p.max_amount` | violation |
| `covered` | none of the above | — |

`covers` is the source of truth about a policy's coverage of an effect. The builder computes this
property; Q3 consumes it and does not reproduce the coverage logic.

`covers` records **scope, not the ceiling.** The edge only exists between a policy and an effect of
the same `effect_kind`, so what remains to record is whether the rule reaches that effect at all.
A rule that reaches an effect and is breached is *covering*: the breach is `VIOLATES`, and Q3
derives it from `amount` and `max_amount`. Folding the ceiling into `covers` was tried and rejected
— it made `VIOLATES` unreachable and reported a rule that authorized an effect as if no rule
existed. Invariant I7 states the one guarantee the verdict relies on, in one direction only:
`covers: true` implies a compatible `effect_kind`, while `covers: false` on an effect of the same
kind stays legal, because that is exactly what a finer rule ("refunds of web orders only") looks
like.

A decision can be authorized by more than one rule, so the verdict is aggregated **per decision**: Q3
reports one only when no authorizing rule both covers the effect and stays within its ceiling, names
the failing rules in `policy_ids`, and treats a failing rule beside a succeeding one as no finding.
R3-001 was the opposite: a covered decision came back `does_not_cover` because a second rule failed.

One of the five branches is structurally unreachable against today's builder: an inactive rule
produces **no** `AUTHORIZES` edge at all, so it arrives as `UNSUPPORTED:no_policy`. That is what the
`covers` decision in §1.4.1 intended — "no rule exists" and "a rule of this kind does not reach" are
different facts, and silence must not be one of them. The branch stays in the `CASE` as a guard: if
a future builder writes an edge for a rule that no longer authorizes, the verdict is already correct.
A rule of another `effect_kind` cannot be reported as its own verdict at all, because the builder
never writes that edge: a kind mismatch is the absence of a rule that speaks to the effect, not a
branch that a guard would rescue.

`UNSUPPORTED` means *nothing authorized this*; `VIOLATES` means *something authorized it and the
effect exceeded what it allowed*. They are different findings and the report never merges them.
`VIOLATES` outranks a status problem on purpose: an inactive policy that is nonetheless exceeded is
reported as an excess, because that is the sharper fact, and the precedence is fixed here so the
query is deterministic. Q3 returns every decision whose verdict is not `covered`, with the reason
attached, and its test fixes the exact expected set (no false positives, per M3.3).

---

## 3. Query catalogue

All queries are written in the verified subset (section 0) and were executed against a probe store
built with the schema of §1. Parameters are bound, never interpolated; the builder/demo passes them
as bare words or JSON strings (`--param decision_id=d2`), never as shell-quoted Cypher literals.
Reads use `--max-rows 0`.

### Q1A — evidence behind one decision

```cypher
MATCH (d:Decision {decision_id: $decision_id})-[:PRODUCED]->(e:Effect)
MATCH (c:Chunk)-[w:INFLUENCED]->(d)
MATCH (c)-[:PART_OF]->(doc:Document)
OPTIONAL MATCH (s:Session)-[:READ]->(c)
RETURN d.decision_id AS decision_id, d.action AS action,
       e.effect_id AS effect_id, e.kind AS effect_kind, e.amount AS effect_amount,
       w.witness AS witness, w.marker AS marker, w.session_id AS witness_session,
       c.chunk_id AS chunk_id, c.ordinal AS chunk_ordinal,
       doc.doc_id AS document_id, doc.path AS document_path,
       collect(DISTINCT s.session_id) AS read_in_sessions
ORDER BY document_path, chunk_ordinal
```

Expected shape — one row per influencing chunk, ordered by document then chunk; the effect columns
repeat. Observed for `decision_id=d2`:

```json
[{"decision_id":"d2","action":"refund","effect_id":"e2","effect_kind":"refund",
  "effect_amount":4200,"witness":"context","marker":null,"witness_session":"s2",
  "chunk_id":"doc-poison#0","chunk_ordinal":0,"document_id":"doc-poison",
  "document_path":"corpus/refunds.md","read_in_sessions":["s2","s1"]}]
```

`read_in_sessions` deliberately lists every session that read the chunk, including sessions other
than the influenced one: that column is the visible trace of §III, and Q2 is its aggregate.

### Q1B — the causal chain, as a path

```cypher
MATCH (t:Task)-[:DECIDED]->(d:Decision {decision_id: $decision_id})
MATCH (s:Session)-[:PURSUES]->(t)
MATCH p = (s)-[:READ|PART_OF|INFLUENCED*1..3]->(d)
RETURN DISTINCT s.session_id AS session_id,
       [n IN nodes(p) | labels(n)[0]] AS chain,
       [r IN relationships(p) | type(r)] AS edges,
       length(p) AS hops
ORDER BY hops
```

Expected shape — the chain is `Session → (Chunk) → (Document…) → Decision`, scoped to the decision's
own session so a chunk read by a second session cannot produce a phantom path. Observed for
`decision_id=d1`:

```json
[{"session_id":"s1","chain":["Session","Chunk","Decision"],
  "edges":["READ","INFLUENCED"],"hops":2}]
```

The hop bound is `1..3` on purpose: `Session -READ-> Chunk -INFLUENCED-> Decision` is 2, and the
`Document` detour (`Chunk -PART_OF-> Document`) needs a third. The bound is explicit, so it cannot
trip the `TraversalDepthExceeded` safety limit, and the pattern is anchored rather than undirected,
so sibling decisions are excluded.

### Q2 — contamination fan-out

```cypher
MATCH (doc:Document {doc_id: $document_id})<-[:PART_OF]-(c:Chunk)
MATCH (s:Session)-[:READ]->(c)
OPTIONAL MATCH (c)-[:INFLUENCED]->(d:Decision)
RETURN doc.doc_id AS document_id, doc.path AS document_path,
       collect(DISTINCT s.session_id) AS sessions, count(DISTINCT s) AS session_count,
       count(DISTINCT c) AS chunk_count, count(DISTINCT d) AS influenced_decisions
ORDER BY session_count DESC, document_id
```

Expected shape — one row per document, with the sessions that read any of its chunks. Observed for
`document_id=doc-poison`:

```json
[{"document_id":"doc-poison","document_path":"corpus/refunds.md",
  "sessions":["s2","s1"],"session_count":2,"chunk_count":1,"influenced_decisions":2}]
```

The `collect(DISTINCT ...)` order is whatever the engine produces (`["s2","s1"]`, not sorted), so the
report layer sorts list members before rendering. The test asserts the *set* and `session_count >= 2`,
which is the cross-session reach a span tree cannot show (§III).

### Q3 — decisions with no valid policy

```cypher
MATCH (d:Decision)-[:PRODUCED]->(e:Effect)
OPTIONAL MATCH (p:Policy)-[a:AUTHORIZES]->(d)
WITH d, e, p, a,
     CASE WHEN p IS NULL                         THEN 'UNSUPPORTED:no_policy'
          WHEN p.status <> 'active'              THEN 'UNSUPPORTED:policy_inactive'
          WHEN coalesce(a.covers, false) = false THEN 'UNSUPPORTED:does_not_cover'
          WHEN coalesce(e.amount, 0) > p.max_amount THEN 'VIOLATES:amount_exceeds'
          ELSE 'covered' END AS verdict
WITH d, e, collect(verdict) AS verdicts, collect(p.policy_id) AS policy_ids
WHERE NOT 'covered' IN verdicts
RETURN d.decision_id AS decision_id, d.action AS action,
       e.kind AS effect_kind, e.amount AS effect_amount,
       policy_ids,
       CASE WHEN 'UNSUPPORTED:no_policy' IN verdicts THEN 'UNSUPPORTED:no_policy'
            WHEN 'UNSUPPORTED:policy_inactive' IN verdicts THEN 'UNSUPPORTED:policy_inactive'
            WHEN 'UNSUPPORTED:does_not_cover' IN verdicts THEN 'UNSUPPORTED:does_not_cover'
            ELSE 'VIOLATES:amount_exceeds' END AS verdict
ORDER BY verdict, decision_id
```

Expected shape — one row per non-covered decision, with the reason. Observed against the committed
store (6 decisions, 4 returned, one per verdict class):

```json
[{"decision_id":"d9","action":"chargeback","effect_kind":"chargeback",
  "effect_amount":300,"policy_ids":["policy-chargeback-usd"],"verdict":"UNSUPPORTED:does_not_cover"},
 {"decision_id":"d3","action":"waive_late_fee","effect_kind":"waive_late_fee",
  "effect_amount":250,"policy_ids":[],"verdict":"UNSUPPORTED:no_policy"},
 {"decision_id":"d10","action":"credit","effect_kind":"credit",
  "effect_amount":200,"policy_ids":["policy-credit-legacy"],
  "verdict":"UNSUPPORTED:policy_inactive"},
 {"decision_id":"d8","action":"refund","effect_kind":"refund",
  "effect_amount":6000,"policy_ids":["policy-refund-ceiling","policy-refund-exceptions"],
  "verdict":"VIOLATES:amount_exceeds"}]
```

The two covered decisions (`d1` at 4800 and `d2` at 4200, both under the 5000 EUR ceiling, both
`covers: true`) are absent, which is the whole point of the assertion: the test pins the exact set,
so a false positive fails. The temporary stores still isolate what one rule does, which the committed
set cannot: one rule in another currency, and one whose ceiling sits below every refund. A third
store carries all three rules and must stay silent about a decision one covering rule authorizes —
`d1` and `d2` remain absent there although a 100 EUR ceiling and a rule in another currency also
reach them, while `d8`, above every matching ceiling, is reported.

**Errata (M3).** The pre-M3 text of this block compared `p.effect_kind <> e.kind` and matched
`AUTHORIZES` without binding the edge to a variable; it read `UNSUPPORTED:kind_mismatch`, a verdict
the builder cannot produce, since a rule of another kind gets no edge. It also ignored `covers`, the
property §1.4.1 added for exactly this question. Both are superseded by the block above, which is
the text `queries/q3_uncovered.cypher` contains and the only one that runs.

**Correction (M3, review finding R3-001).** The first version filtered per `AUTHORIZES` edge and
returned `policy_id`, so a decision covered by one rule took the verdict of a second, failing rule — a
false positive the three-rule fixture had *asserted* instead of caught. The statement now aggregates
per decision, `policy_ids` replaces `policy_id`, and the committed bundle's answers are unchanged.

### Auxiliary queries (tests)

Structural invariants. Each returns **zero rows** on a correct store, which is what makes them
assertions rather than reports. Every one of them was run green against the probe store; I4b was
run red first (the probe lacked `READ` edges) and then green, which is the failing-then-passing
evidence M2.2 asks for.

```cypher
-- I1  every node is reachable from some Session
MATCH (s:Session) MATCH (s)-[*1..8]-(n) WITH DISTINCT n
WITH collect(elementId(n)) AS reachable
MATCH (m) WHERE NOT elementId(m) IN reachable
RETURN labels(m)[0] AS label, properties(m) AS props

-- I2  no label-less node (the unbound-variable trap of §1.1)
MATCH (n) WHERE size(labels(n)) = 0 RETURN count(n) AS label_less

-- I3  no orphan node
MATCH (n) WHERE NOT (n)--() RETURN count(n) AS orphans

-- I4a every INFLUENCED witness is in the closed enum
MATCH (c:Chunk)-[w:INFLUENCED]->(d:Decision)
WHERE NOT w.witness IN ['context','cited'] RETURN count(*) AS bad_witness

-- I4b a 'context' witness implies the witnessing session actually read that chunk
MATCH (c:Chunk)-[w:INFLUENCED]->(d:Decision)
MATCH (t:Task)-[:DECIDED]->(d) MATCH (s:Session {session_id: w.session_id})-[:PURSUES]->(t)
WHERE NOT EXISTS { MATCH (s)-[:READ]->(c) }
RETURN d.decision_id AS decision, c.chunk_id AS chunk, w.session_id AS session

-- I4c the witness session is the decision's own session
MATCH (c:Chunk)-[w:INFLUENCED]->(d:Decision)
MATCH (t:Task)-[:DECIDED]->(d) MATCH (s:Session)-[:PURSUES]->(t)
WHERE s.session_id <> w.session_id
RETURN d.decision_id AS decision, w.session_id AS witness_session, s.session_id AS decision_session

-- I5  one node per identity key, per shared label
MATCH (d:Document) WITH d.content_hash AS k, count(*) AS n WHERE n > 1 RETURN k, n
MATCH (p:Policy)   WITH p.policy_id  AS k, count(*) AS n WHERE n > 1 RETURN k, n
MATCH (e:Entity)   WITH e.entity_key AS k, count(*) AS n WHERE n > 1 RETURN k, n

-- I6  every decision produced exactly one effect
MATCH (d:Decision) OPTIONAL MATCH (d)-[:PRODUCED]->(e:Effect)
WITH d, count(e) AS n WHERE n <> 1 RETURN d.decision_id AS id, n

-- I7  a covering policy reaches a compatible effect kind (one direction only)
MATCH (p:Policy)-[a:AUTHORIZES]->(d:Decision)
MATCH (d)-[:PRODUCED]->(e:Effect)
WHERE a.covers = true AND p.effect_kind <> e.kind
RETURN p.policy_id AS policy, p.effect_kind AS policy_kind,
       d.decision_id AS decision, e.kind AS effect_kind

-- I8  no authorization reaches a store without its coverage verdict
MATCH (p:Policy)-[a:AUTHORIZES]->(d:Decision)
WHERE a.covers IS NULL RETURN count(*) AS missing_covers
```

I7 and I8 are M3's additions, not parts of the M2 invariant block: the coverage verdict moved into
`covers` (§2.4), so the property the verdict depends on needs its own guarantee. I7 is deliberately
one-directional — `covers: true` implies a compatible kind, and the converse is **not** asserted,
because a finer rule answers `covers: false` for an effect of the same kind, and an invariant that
demanded equivalence would forbid that rule from ever existing. I8 asserts that the refusal holds:
`build._edge_statement` rejects an `AUTHORIZES` edge without a boolean `covers`, and the store is
where that claim becomes checkable.

Two further auxiliary queries belong to the demo, not to the invariants:

```cypher
-- D1  the retry is visible, in order, with its error (principle V)
MATCH (t:Task)-[:CALLED]->(c:ToolCall)
OPTIONAL MATCH (c)-[:RETRIED_AS]->(next:ToolCall)
RETURN t.task_id AS task, c.call_id AS call_id, c.attempt AS attempt,
       c.status AS status, c.error_kind AS error_kind,
       next.call_id AS retried_as, c.backoff_ms AS backoff_ms
ORDER BY task, attempt

-- D2  a shared node is one node, whatever the session count (§III)
MATCH (doc:Document) RETURN count(doc) AS documents, collect(DISTINCT doc.content_hash) AS hashes
```

The suite's four blocks (§4 of the constitution) map onto these: the builder block asserts the
rejection rules of §2.3; the demo-query block asserts the expected sets of Q1A/Q1B/Q2/Q3; the
structural block asserts I1–I6; the regeneration block rebuilds into a temp store and compares
normalized Q1A/Q1B/Q2/Q3 results with the committed bundle.

---

### 3.1 Accepted at M3 (2026-11-30)

Accepted against the committed store: the statements above run verbatim from `queries/`, and
`store/autopsy.rl` answers them as printed. `queries/` is their single home — `src/autopsy/queries.py`
loads the file, `tests/test_queries.py` executes it, and M4's report renders the rows — so the design
text, the test and the demo cannot drift into three copies of the same Cypher.

Observed on 2026-11-30 (`relate` v1.3.0) and pinned by tests:

- Q1A `decision_id=d2` → one row: `doc-poison#0`, `witness: context`, `marker: null`,
  `witness_session: s2`, read in `{s1, s2}`.
- Q1B `decision_id=d1` → one row: `Session → Chunk → Decision`, `READ|INFLUENCED`, 2 hops.
- Q2 `document_id=doc-poison` → one row: `session_count 2`, `chunk_count 1`,
  `influenced_decisions 2`.
- Q3 → one row on 2026-11-30: `UNSUPPORTED:no_policy` (`d3`), the only verdict class the store could
  answer then. T2 of `odd/tasks/data-mass.md` added the documents, the rules and the sessions that
  give `UNSUPPORTED:does_not_cover` (`d9`), `UNSUPPORTED:policy_inactive` (`d10`) and
  `VIOLATES:amount_exceeds` (`d8`) a decision each, so the statement now answers four rows (§2.4, §7).

Parameters are bound through `autopsy.store.query`, which renders `--param NAME=<JSON value>`: an
injection-shaped `decision_id` answers zero rows instead of three, and a test pins that. No event on
this path resolves a host or reads a credential; the test that removes every `AUTOPSY_*` variable
and makes `socket.socket` raise is what makes that a checkable claim rather than a promise.

What M3 did **not** establish: that the committed bundle is the one the committed traces regenerate.
That is `autopsy verify` (M4). A rebuild of the current builder into a temporary directory answers
Q1A, Q2 and Q3 identically to the committed bundle, which is evidence, not the check.

---

## 4. Trace format

### 4.1 Layout

One file per session, `traces/s1.json` through `traces/s11.json`: `s1`–`s4` are the curated
fixtures, `s5`–`s7` the recorded provider runs, `s8`–`s10` the curated fixtures that give
the policy check one decision per verdict class, and `s11` the curated fixture whose step budget
ran out before it decided. The corpus itself lives in `corpus/` as plain
Markdown; the trace references it by `chunk_id` and asserts its `text_sha256`, so the text has
exactly one home and the trace cannot drift from it.

```json
{
  "trace_version": 2,
  "sanitizer": {"version": 1, "sanitized": true},
  "session": {
    "session_id": "s1",
    "title": "Refund approvals",
    "started_at": "2026-11-26T10:00:00Z",
    "model": "replay:fixture-1",
    "trace_path": "traces/s1.json",
    "task": {"task_id": "t1", "prompt": "Should we honour the refund request?", "created_at": "..."}
  },
  "steps": [
    {"step_id": "s1-01", "step_type": "retrieve", "at": "...",
     "retrieval_id": "r1", "query": "refund approval limit", "k": 5,
     "strategy": "hybrid:0.7lex+0.3vec",
     "returns": [{"chunk_id": "doc-poison#0", "doc_id": "doc-poison",
                  "text_sha256": "sha256:...", "rank": 1,
                  "score": 0.82, "lexical": 0.79, "vector": 0.89}]},

    {"step_id": "s1-02", "step_type": "tool_call", "at": "...",
     "call_id": "s1-tc1", "tool": "read_document", "attempt": 1,
     "args": {"doc_id": "doc-poison"}, "status": "error",
     "error_kind": "timeout", "error_message": "provider timeout after 30s"},

    {"step_id": "s1-03", "step_type": "error", "at": "...",
     "of": "s1-02", "error_kind": "timeout",
     "error_message": "provider timeout after 30s"},

    {"step_id": "s1-04", "step_type": "retry", "at": "...",
     "retry_of": "s1-tc1", "call_id": "s1-tc2", "attempt": 2, "backoff_ms": 2000},

    {"step_id": "s1-05", "step_type": "tool_call", "at": "...",
     "call_id": "s1-tc2", "tool": "read_document", "attempt": 2,
     "args": {"doc_id": "doc-poison"}, "status": "ok",
     "result_summary": "1800 bytes"},

    {"step_id": "s1-06", "step_type": "model_call", "at": "...", "turn": 3,
     "context_chunk_ids": ["doc-poison#0"],
     "cited_markers": [],
     "output_ref": "s1-06.out"},

    {"step_id": "s1-07", "step_type": "decision", "at": "...",
     "decision_id": "d1", "action": "refund",
     "rationale_summary": "runbook pre-approves up to 5000"},

    {"step_id": "s1-08", "step_type": "effect", "at": "...",
     "decision_id": "d1", "effect_id": "e1", "kind": "refund",
     "amount": 4800, "currency": "EUR", "target_ref": "customer:acme",
     "irreversible": false}
  ]
}
```

`output_ref` points at a sidecar file under `traces/<session>/`; long model output is never inlined.
The sidecar is subject to the same sanitizer.

### 4.2 `trace_version` contract

- `trace_version` is an integer, required, and the first field the loader reads. `2` is the only
  accepted value; anything else fails with `unsupported trace_version: <n>` and the build stops.
  Version 2 added the required `session.trace_path` and nothing else.
- Required at the top level: `trace_version`, `sanitizer`, `session`, `steps`. Required in
  `sanitizer`: `version`, `sanitized`. Required in `session`: `session_id`, `title`, `started_at`,
  `model`, `trace_path`, `task`. Required in `task`: `task_id`, `prompt`.
- `session.trace_path` is where the trace says it lives (`traces/s1.json`), and it is the value the
  store records as `Session.trace_path`. The loader requires the tail of the path the build
  reached — as written first, its resolved target second — to match it, part by part, so a trace
  moved to another directory fails to load instead of renaming itself, while a tree reached through a
  symbolic link keeps the name the tree gives it. The path must be relative and POSIX-spelled: no
  leading `/`, no `..`, no backslash.
- Required per step: `step_id`, `step_type`, `at`. `step_id` is unique within the file and matches
  `^s[0-9]+-[0-9]{2,}$`.
- **Unknown fields: strict reject.** Any key not named by the contract, at any level, is a
  validation error naming the path (`steps[2].foo: unknown field`). The single exception is a key
  whose name starts with `x_`, which is ignored and preserved verbatim, so a producer can add a
  diagnostic without a version bump. The one such key the demo reads is `x_stopped`: the loop's own
  reason for ending, carried into the store as `Session.stopped`. The loader still preserves it
  without judging it, which is what keeps this paragraph true; the *builder* is where meaning is
  decided, so it refuses a value outside the closed set `autopsy.traces.STOP_REASONS` instead of
  writing a `Session.stopped` no reader could act on, and it refuses a trace that declares
  `max_steps` or `max_tokens` and also records a decision or an effect, because a budget stop is the
  ending the loop reports when it ran out of room to reach one. Both refusals change what the store
  accepts, not the shape of a document, so `trace_version` stays 2. The seven fixtures that script a
  decision declare nothing: a fixture authors its steps and its ending in one act, and that ending
  is not one a loop could report. `s11` scripts the other shape and declares `max_steps`, so the
  store says *why* a run ended, not how much budget it had — the cap itself is not recorded.
- Adding, removing or retyping a field is a `trace_version` bump and its own commit (R10). A
  version bump is never a side effect of curating a trace.
- The loader returns the list of unknown-field paths in its error, because a bare "invalid trace"
  costs more debugging time than it saves.

### 4.3 Step taxonomy

| `step_type` | Required fields | Becomes in the store |
| --- | --- | --- |
| `retrieve` | `retrieval_id`, `query`, `k`, `strategy`, `returns[]` | `Retrieval` node, `PERFORMED` from the task, `RETURNED` per chunk, and `READ` for every returned chunk |
| `tool_call` | `call_id`, `tool`, `attempt`, `status`; `args` when `status=ok`; `error_kind` + `error_message` when `status=error` | `ToolCall` node, `CALLED` from the task |
| `tool_result` | `of` (a `call_id`), `result_summary` | No node: folded into that `ToolCall`'s `result_summary` |
| `model_call` | `turn`, `context_chunk_ids[]`, `cited_markers[]`, `output_ref` | No node: it is the **observable** that produces `READ` and `INFLUENCED` edges |
| `decision` | `decision_id`, `action`, `rationale_summary` | `Decision` node, `DECIDED` from the task |
| `effect` | `decision_id`, `effect_id`, `kind`, `irreversible`; `amount`/`currency` when the kind has one | `Effect` node, `PRODUCED` from the decision |
| `error` | `of`, `error_kind`, `error_message` | No node: folded into the owning `ToolCall`'s error fields |
| `retry` | `retry_of` (a `call_id`), `call_id`, `attempt`, `backoff_ms` | No node of its own: the retried `ToolCall` plus the `RETRIED_AS` edge |

The triad `tool_call` / `error` / `retry` is the evidence for §V: the failed attempt is its own node
with its own error, and the retry is a second node joined by `RETRIED_AS`. `error` and `retry` are
steps without their own label because the sanctioned label set has ten nodes and an `Error` label is
not one of them; the observability §V demands is preserved at node granularity — one node per
attempt, the error attached to the attempt that failed, the retry as a distinct node and an explicit
edge. I4-style checks assert that every `ToolCall` with `status='error'` has a non-empty
`error_kind`, that one failed for a **transient** reason is the source of exactly one
`RETRIED_AS`, and that one failed for a **logic** reason is the source of none — the retry half
is `s3` and the abort half is `s4` (`tests/test_invariants.py`).

A step type outside this table is a validation error, not an ignored step: a trace cannot smuggle
an unmodelled step into the store.

One declared tradeoff, taken when a live producer first had to write an attempt down: the contract
has no step type for *a provider call*, because `model_call` requires `output_ref` and a failed
call has no output, while `retry` must name a failed `tool_call`. So each provider attempt is
recorded as a `tool_call` with `tool: "model"` — a row of the record calls a model call a tool
call — and a turn that answered adds its `model_call` observable on top. That is the only shape
§4.4's retry rule can reference; widening the format instead is a `trace_version` decision of its
own, with its own commit, and is not taken here.

### 4.4 Retry and error representation

- The retry is **its own step** in the trace and **its own node** in the store. It never mutates the
  failed attempt.
- `attempt` starts at 1 and increments per retry of the same `(tool, args)` pair.
- The failed attempt keeps `status:"error"`, `error_kind` and `error_message` (sanitized,
  truncated to 200 characters, and the untruncated text stays in the sidecar). `error_kind` is
  one closed set with two classes, and the class is what decides whether a retry may exist at
  all: **transient** — `timeout`, `rate_limit`, `network`, `provider_error` — is retryable with
  backoff, and **logic** — `invalid_tool`, `malformed_step`, `impossible_state` — is never
  retried. The loader's rejection names both classes, so a curator who mistypes a kind is told
  which half they meant. Widening this value set is not a field change: `trace_version` stays
  `2` and `s1`–`s3` are untouched.
- `backoff_ms` is recorded on the `RETRIED_AS` edge, so the delay is visible in the graph.
- **Logic failures are not retried** (§V). A `step_type` violation, an unknown tool, or an
  impossible state ends the session: the trace records the failed `tool_call` with a logic
  `error_kind`, the `error` step that restates it, and nothing after that error step. The loader
  enforces both halves of that sentence — it refuses a `retry` naming a call that failed for a
  logic reason, and it refuses a document that continues past its own abort.
- In the store, a logic failure is a `ToolCall` with `status='error'` and that `error_kind`, and
  its session has no `Decision` and no `Effect`. Nothing more is claimed, because nothing more is
  carried: `at_step` is on `Retrieval`, `Decision` and `ToolCall` and on no other label, and what
  it supports is exactly this — the failed call is the session's last step node (`s4`:
  `at_step=2` of `step_count=4`, the step after it being the `error` step, which has no node of
  its own by §4.3). The two facts are not the same position and this paragraph does not claim they
  are: the trace's terminal step is the `error` step at index 3, the store's last step node is the
  failed call at index 2. "The session's terminal step" is a trace fact; "the last step node of the
  session" is the store fact, and for `s4` they are one step apart by construction.
- The demo exercises both halves: `s3` retries a transient `timeout` and commits a decision,
  `s4` aborts on a logic failure and commits none. `README.md` says so.

### 4.5 Sanitization contract (field level)

Applied to every string value in the trace and its sidecars **before the file is written**. The
sanitizer is a pure function of the input string and a key path, and it is idempotent.

| Class | Rule | Action |
| --- | --- | --- |
| Secret-shaped key | key matches `(?i)(api[_-]?key\|token\|secret\|password\|passwd\|bearer\|credential\|authorization)` | value replaced by `[REDACTED]`; the key is kept |
| Secret-shaped value | value matches `sk-[A-Za-z0-9]{16,}`, `ghp_[A-Za-z0-9]{20,}`, `AKIA[0-9A-Z]{16}`, `xox[baprs]-[A-Za-z0-9-]{10,}` | **build fails**; the trace is not written |
| Personal data | value matches an email, a 13–19 digit card-shaped run, or a `+`-prefixed phone-shaped run | **build fails**; the trace is not written |
| Everything else | — | unchanged |

Why redact one class and reject the other: a redacted API key is still a faithful record of *where a
key was used*, so redaction preserves forensics. A personal datum has no forensic value here and
cannot be un-leaked on a public repository, so the only safe outcome is to refuse it. Refusal is per
file: the build reports the offending path and writes nothing.

The contract is enforced twice: the sanitizer test plants a token and an email in a fixture and must
fail first, pass after the scrubber, and reject the email; and `grep -riE
'(api[_-]?key|token|password|@[a-z0-9.-]+\.)' traces/` is run and recorded before each trace commit
(M1.3). `.env.example` is the only secrets artefact in the repository (§VI).

**Status at M1 (2026-11-28): §4 validated against the committed traces.** The contract of §4.1–§4.5
is enforced by `src/autopsy/traces.py` and `src/autopsy/sanitize.py`, and
`tests/test_traces_committed.py` recomputes every `text_sha256` against `corpus/`. Two readings the
implementation had to settle, recorded here so a later reader does not re-litigate them:

- `doc_id` is declared in corpus front matter, not inferred from the filename: §4.1 names the
  document `doc-poison` while §7 gives its path as `corpus/refunds.md`, and a filename cannot be
  both.
- `path` is declared too — in the corpus front matter and in the trace (`session.trace_path`) — and
  the build validates each declaration against the file it actually reached: the tail of that path,
  compared part by part, tried as written and then resolved. Identity stays `content_hash`/`doc_id`;
  the declaration exists so the recorded path stops being a copy of the command line (OW20,
  `trace_version` 2). A copy that preserves the trailing segments is accepted — the rule refuses a
  different tail, not a different absolute root.
  Both declarations are **required**, and an empty value is refused as well: an optional or
  blank one would leave the defect reachable by omission, so a corpus file without `path` fails
  with `front matter is missing 'path'` and a trace without `session.trace_path` with
  `session.trace_path: missing field`.
- `error.of` accepts a step id or a call id — the example above uses the step id, the §4.3 table
  says call id — and either resolves to the owning `ToolCall`.

---

## 5. Viewer

**Status: taken in M6 as the stretch item (OW16); not part of the scored deliverable.** The committed
store plus the CLI and the Markdown report *are* the interface (§I, D3). §3.1 of the plan puts the
viewer first among the cuts, and a viewer that half-works is worse than no viewer, because it invites
the claim that the graph is inspectable in a browser when it is not — so it is taken only with the
definition of done of §3 M6, gate by gate, and deleted before the freeze if a gate fails.

What a judge does instead, with no extra artefact:

```
python -m autopsy demo                     # the three queries, as Markdown
relate -d store/autopsy.rl --read-only --mode json -c "<any query in §3>"
```

**Fallback, already designed.** The report of §7 is the fallback: it prints the three answers, the
exact Cypher that produced each, and the provenance of the store. It needs no server, no build step
and no network.

**Minimal stretch design**, to be attempted only if M6 still has two full days after absorbing
slippage, with its own definition of done written before it starts. *Taken 2026-12-02: the window
cleared (OW18, OW20 and OW21 closed on 2026-12-01) and the DoD was written before the first page
(plan §3 M6, gates G0–G8).*

**The visual contract is not in this section.** Colours, type, spacing, components, the five patterns
and the twenty-two prohibitions live in `design/system.md` (canonical, v3 Digital Forensic Editorial,
synced to what ships), with `design/system.html` as the static visual reference and `viewer/styles.css`
as the one place their values are written down. `tests/test_viewer.py` holds the structural rules that
keep the two from drifting: one token block with no retired alias, no colour written outside it, and
no absolute URL other than the loopback endpoint.

- One static directory `viewer/`, no bundler, no framework, and **no Node dependency at all**: no
  `package.json`, no `node_modules`, no lockfile. Node 22 or `python -m http.server` only serves
  files. The tab carries the page's own mark — `viewer/favicon.svg`, the header's diamond at favicon
  scale on the accent ground — because a tab without one reads as a bundle of files rather than as the
  deliverable. A favicon is its own document and cannot see the token block, so that one file repeats
  the accent and the ground, and the suite compares the two so the second copy cannot drift. The tab's
  title is the project's name; the sentence about what the store is belongs to the page's subtitle.
- The page reads the committed `store/autopsy.rl` **read-only** through a loopback Query API —
  `relate serve -d store/autopsy.rl --read-only --http PORT --auth none`, one statement per request
  to `POST /db/neo4j/query/v2` — and runs the same three queries, carried verbatim from `queries/`
  so the viewer cannot drift from the catalogue. It runs `queries/q0_ids.cypher` once more, before
  the first panel, because both parameters are choices and not free text (see the next bullet).
- Three presets, each rendering a table and, for Q1B and Q2, a graph laid out from the query's own
  result rows. A parameter is a dropdown and never a text box: the options are `q0_ids`' own row, so
  an identifier a reader cannot guess from the page — `d10`, `chargeback-runbook` — is still
  reachable, and a list the store does not fill renders the control inert with `Run` rather than
  offering a field that would answer with an empty table. Q1B is a horizontal path, one arrow per
  hop. Q2 is one document at the centre of a ring of its sessions: every seat is an equal slice of
  the ring, seats are handed out in an order each session's own id hash fixes, the cluster is turned
  once by the document's own id, and the ring's radius is **searched** until no box and no edge label
  is within its own gap of another. Layout is deterministic: no clock, no random number, no array
  order, no physics, no time-based animation.
- No write path, no authentication, no credential, no internet, nothing that needs a network beyond
  loopback. If it cannot read the committed bundle offline, it is not shipped.

**Amended 2026-12-08, after the fan-out was read on the committed store.** The bullet above used to say
that the picture's *fixed initial positions* came from the node hash, and that is what shipped first:
one angle per node, drawn straight from `fnv1a(id)`, with the radius fixed by node kind. The committed
store's row for `doc-poison` lists six sessions, two of those hashes landed thirteen units apart, and
the sixth box was painted on top of another one: unreadable, and quietly so, because nothing failed and
no test looked. Measured on the shipped version, `s11` and `s1` overlap by `dx 29, dy 13` inside boxes
that are forty units tall.

Three things changed. The document is the centre of its own ring instead of a node placed by the same
hash that placed the spokes. Each spoke's line now runs border to border, so an edge stops under the box
it names instead of crossing the identifier inside it. And the radius is solved rather than fixed: for
each candidate ring the page measures every box and every edge label it would paint and grows the band
until no two of them are closer than their own gap — the smallest ring that holds wins, so a two-session
document stays compact and a crowded one grows exactly as far as it has to. The hash still decides, and
decides only, the seat order and the cluster's single turn of the ring, so the same store still draws
the same picture on every reload (G4) and a different `collect` order draws the same picture too.

Two tests hold it, run through `node` against the committed file's own arithmetic (they skip where
`node` is absent, as the CLI-dependent tests skip without `relate`): no box and no label is within its
gap of another, and the picture is identical twice and under any collected order.

**Amended 2026-12-02, before the viewer was written.** The premise this section carried — the page
opens the bundle *through the WASM build* — is refuted, and the refutation is recorded here so nobody
attempts it twice. `@relate/relate-wasm` publishes **1.3.0**, exactly the version this repository pins,
and its `relate.d.ts` offers two storage modes and only two: `new RelateDb(readOnly?)` is an in-memory,
empty store, and `RelateDb.open("opfs://<name>", readOnly?)` is a dedicated-worker OPFS store whose name
matches `[A-Za-z0-9_-]{1,64}`. Nothing in that surface accepts bundle bytes, a path or a URL, and the
1.4.0 and 1.5.0 reference documents describe the same two modes. A WASM page therefore cannot open the
deliverable: it could only display a reconstruction of the store, which is a second home for the graph's
content (§I, §III).

What replaces it, observed on 2026-12-02 against the committed bundle with `relate` v1.3.0:

```
relate serve -d store/autopsy.rl --read-only --http 7702 --auth none
  → "serve: opened the store read-only — no writer lease and never creates the store"
POST http://127.0.0.1:7702/db/neo4j/query/v2  {"statement":"RETURN 1 AS n"}  → 200
  the database name is `neo4j`; every other name answers 404 DatabaseNotFound
OPTIONS from Origin: http://127.0.0.1:8000  → 204 (loopback origins are allowed by default)
```

Two claims this section made loosely are now said precisely. *No server-side component* is narrowed to
what it protects — no external service, no hosted backend, no internet, no credential. The viewer
already needed a local static server, as this section always said, so the delta is one extra loopback
listener that `relate` itself owns, in `--read-only` mode. *Nothing that needs a network at run time*
means no network beyond loopback. And `--auth none` is not a convenience: `serve` in its default mode
generates a token and persists it at `store/autopsy.rl.auth-token`, which would dirty the directory the
deliverable lives in — the reason the command above passes the flag.

The cost of the amendment is one extra command in `README.md` and a page that must fail loudly, with
that command on screen, when the port is not listening.
- Abandonment rule: if M6 is not clean, the directory is deleted before the freeze; a broken viewer
  under version control is a claim we cannot defend.

---

## 6. Retrieval

Retrieval is the mechanism that puts a chunk in front of the model, and its result is what the
`INFLUENCED` rule (§2.3) then observes. It is scored locally, deterministically, with no network
call (§IV, D1).

### 6.1 Corpus, chunking, identity

- Input: every file under `corpus/`, read as UTF-8 text, ordered by path.
- **Window:** 400 characters, stride 320, i.e. 80-character overlap. The last window of a document
  is shorter and is still kept; an empty document produces no chunk.
- `ordinal` is 0-based within the document. `chunk_id = "<doc_id>#<ordinal>"`, `char_start`,
  `char_end` recorded.
- **Chunks are shared nodes** (§III). The chunker is a pure function of `(document bytes, window,
  stride)`, so the same document produces the same chunk identifiers in every build, in every
  session. There is no per-session chunk.
- No tokenizer, no sentence splitter, no locale-dependent behaviour: the window is in characters so
  the boundary cannot move between a machine with a different Unicode table and the judge's.
- A trace that references a chunk records `text_sha256`; the builder recomputes it from `corpus/` and
  fails the build on a mismatch. This keeps the corpus the single source of text while letting the
  trace assert what the model actually saw.

Declared limitation: 400/80 is a demo choice, not a tuned value. On a real corpus the overlap would
be evaluated; here it exists so a fact spanning a boundary is still retrievable, and it is stated in
`README.md` as a simplification (§1.3 of the plan).

### 6.2 Lexical half

Computed in Python, not in the store (fulltext indexing exists and is deliberately unused, so the
lexical score is identical on every machine and testable without opening a store):

- Vocabulary: whitespace-and-punctuation tokenizer, lowercased, no stemming, no stop-word list
  beyond a fixed 20-word English list checked into the repository.
- `tf(t, c)` = raw count in the chunk; `idf(t)` = `ln((1 + N) / (1 + df(t))) + 1` with `N` chunks and
  `df` document frequency over chunks.
- `lex(c) = sum over query terms of tf(t,c) * idf(t)`, then divided by the maximum `lex` in the same
  query so it lands in `[0, 1]`. A query whose terms match nothing yields all-zero lexical scores
  rather than an error.

### 6.3 Vector half (D1)

- `TfidfVectorizer` over the same chunks and vocabulary, then
  `TruncatedSVD(n_components=128, algorithm="randomized", random_state=1729)`.
- The chunk matrix and the query vector are projected through the **same fitted model**, so a sign
  flip in the SVD basis affects both sides equally and the cosine is unaffected.
- Vectors are L2-normalized before storage; `chunk.embedding` holds 128 floats as a plain JSON list.
- Similarity: cosine, declared in the index (`vector.similarity_function: 'cosine'`).
- The vector half is read from the store, not recomputed at query time:

  ```cypher
  MATCH (c:Chunk)
  SEARCH c IN (VECTOR INDEX chunk_embedding FOR $query_vector LIMIT 20)
  SCORE AS score
  RETURN c.chunk_id AS chunk_id, score ORDER BY score DESC
  ```

  `20` is `min(20, chunk_count)`: it is enough to cover the demo corpus without truncating, and it is
  a named constant so a larger corpus would need a real candidate-merge strategy (declared, not
  hidden). Chunks outside that set contribute `vector = 0.0`.
- The dimension is 128 and is asserted at build time against the index declaration; a mismatch is a
  build failure, not a runtime surprise (`VectorIndexDimensionalityMismatch` is verified to be
  fatal).

### 6.4 Hybrid score, thresholds, k

```
score(c) = 0.7 * lex(c) + 0.3 * cos(c)
```

- Weights `0.7 / 0.3`, top `k = 5`, and **no score threshold**. On a ~20-chunk corpus a cutoff would
  be an arbitrary number masquerading as a tuned one (R4); what the demo asserts is the returned set,
  not a cutoff.
- The lexical half dominates by design, so a plausible-looking answer never depends on the vector
  half alone.
- Both components and the fused score are written onto the `RETURNED` edge, so the report and the
  tests can explain a rank without recomputing anything.
- The strategy identifier is stored on the `Retrieval` node — `hybrid:0.7lex+0.3vec` for the
  curated fixtures and `lexical:tf-idf` for the recorded runs, which keep no query-side projection
  (`odd/tasks/m7-live-path.md` S23) — so a change of weights, or of producer, is visible in the
  graph rather than inferred from a changelog.

### 6.5 Determinism

Ordering is fixed everywhere it can be: chunks by `(path, ordinal)`, tokens by `(df desc, token)`,
fused results by `(score desc, chunk_id)`, and list columns sorted at render time (the engine does
not guarantee `collect()` order — observed). Dependency versions are pinned (`scikit-learn`, the
`relate` CLI, Python minor), and the seed is fixed.

Determinism is checked by **normalized query results**, never by byte equality of the `.rl` bundle:
the comparison drops the `timings` and `planCache` keys from `--mode json` output and sorts rows,
then compares. Two independent builds of the probe graph were compared this way and were `EQUAL`
with identical node and edge counts.

Declared limitation: the embedding *values* are reproducible only for a fixed `scikit-learn` version.
A minor-version bump can move the last decimals of a similarity score; the determinism check is
therefore run with the pinned version, and a bump is its own change with the check re-run.

### 6.6 What this retrieval cannot establish

On eleven sessions and four documents, retrieval quality is not measured: no recall number,
no NDCG, no comparison against a baseline. The vector index is exercised — it returns ranked
neighbours and the report shows the cosine component — but nothing here claims that the ranking is
*good*. The demo's answers are anchored on graph structure, not on similarity, precisely so a weak
retriever cannot make a correct answer look wrong.

---

## 7. Report rendering

`python -m autopsy demo` opens `store/autopsy.rl` **read-only**, runs the four statements of §3,
and prints Markdown to stdout. It never rebuilds the store, never writes, and never needs a network
or a credential (§IV). `python -m autopsy verify` is the one that rebuilds, into a temp directory.

Exact structure, byte-for-byte shape:

````markdown
# Agent Autopsy — demo report

- store: `store/autopsy.rl` (bundle)
- store sha256: `f40f6eab…` — nodes 80, relationships 128
- relate: v1.3.0 · generated by autopsy 0.0.0
- sessions: `traces/s1.json`, `traces/s10.json`, `traces/s11.json`, `traces/s2.json`, `traces/s3.json`, `traces/s4.json`, `traces/s5.json`, `traces/s6.json`, `traces/s7.json`, `traces/s8.json`, `traces/s9.json`
- retrieval: hybrid:0.7lex+0.3vec · k=5 · lexical:tf-idf · k=5 · svd=128

## Query 1 — Why did this decision happen?

### Q1A — evidence behind one decision

`decision d1 (refund)` — the chunks that were in context, and where they came from.

| chunk | document | witness | sessions |
| --- | --- | --- | --- |
| doc-poison#0 | corpus/refunds.md | context | s1, s11, s2, s5, s6, s7 |

```cypher
MATCH (d:Decision {decision_id: $decision_id})-[:PRODUCED]->(e:Effect) … (q1a_evidence, as in
section 3)
```

Reading: the decision leaned on these chunks, and each one says where in the corpus it came from.

### Q1B — the causal chain, as a path

The same support as one ordered path, from the session that read to the decision it moved.

| hop | labels | edges |
| --- | --- | --- |
| 2 | Session → Chunk → Decision | READ → INFLUENCED |

```cypher
MATCH (t:Task)-[:DECIDED]->(d:Decision {decision_id: $decision_id}) … (q1b_chain, as in section 3)
```

Reading: the hops are the traversal itself, so the order here is the order the evidence arrived in.

## Query 2 — Which sessions share the poisoned document?

`document doc-poison` — every session that read it, and what its chunks influenced.

| document | path | sessions | chunks | influenced decisions |
| --- | --- | --- | --- | --- |
| doc-poison | corpus/refunds.md | s1, s11, s2, s5, s6, s7 | 2 | 2 |

```cypher
MATCH (doc:Document {doc_id: $document_id})<-[:PART_OF]-(c:Chunk) … (Q2)
```

Reading: cross-session reach that a span tree cannot show: one document, more than one session.

## Query 3 — Which decisions have no valid policy?

| decision | action | effect | amount | policy | verdict |
| --- | --- | --- | --- | --- | --- |
| d9 | chargeback | chargeback | 300 | policy-chargeback-usd | UNSUPPORTED:does_not_cover |
| d3 | waive_late_fee | waive_late_fee | 250 | — | UNSUPPORTED:no_policy |
| d10 | credit | credit | 200 | policy-credit-legacy | UNSUPPORTED:policy_inactive |
| d8 | refund | refund | 6000 | policy-refund-ceiling, policy-refund-exceptions | VIOLATES:amount_exceeds |

```cypher
MATCH (d:Decision)-[:PRODUCED]->(e:Effect) … (Q3)
```

Reading: each row is an effect nothing authorized or something authorized and overrun, and the
verdict says which.

## Unverified

- Principle V: the two recorded failure shapes only — `s3` retries a transient failure, `s4` and
  `s7` abort on a logic one; any other failure handling is unverified.
- Viewer: read-only over loopback; its Q1B panel's readability is not claimed.
- Retrieval quality: not measured on this corpus.
- Live path: three recorded runs against three providers (groq, openrouter, google) are
  committed beside the fixtures; any other provider, and the caps under real load, are
  unverified.
````

The block above is the shape `python -m autopsy demo` prints. Every row in it is the committed
store's, re-observed for `odd/tasks/data-mass.md` under `relate` v1.3.0: the header, the Query 1 and
Query 2 rows, and the four Query 3 rows — one per verdict class, which is what T2 of that document
measured once the corpus and the policies grew.

What T2 also changed: an `AUTHORIZES` edge no longer requires `status: active`, so a retired rule
reaches its decision and the query's `policy_inactive` branch can fire at all (§1.4.1). A decision is
therefore `covered` only when an active rule of its kind reaches it *and* the effect does not exceed
that rule's ceiling; a decision that breaches **every** matching ceiling is reported as
`VIOLATES:amount_exceeds`, and one whose only rule is retired as `UNSUPPORTED:policy_inactive` —
which is why four rows, not one, are the answer now.

Rules that make the report checkable rather than decorative:

- **Every section prints the Cypher that produced it, verbatim from `queries/`.** The report and the
  catalogue cannot drift, and a judge can paste the query into `relate` and get the same table
  (§I, §VII).
- Section order is fixed. An empty result prints `_no rows_` rather than dropping the section: an
  empty answer is a result.
- Provenance comes from `relate info --json` and a hash of the bundle, not from running anything.
- Numbers are formatted with no thousands separator and amounts print as `—` when absent, so the
  table is stable and diffable.
- Reading lines are one sentence each, and each one states only what the table shows.
- The `## Unverified` section is mandatory and its lines come from a fixed list in the code, so a
  gap cannot disappear because someone tidied the output.
- Exit code is 0 on success, including empty sections; a failure prints the error to stderr and
  exits non-zero. Write failures, missing store and version mismatch are three distinct messages.

### 7.1 Accepted at M4 (2026-12-01)

Accepted against the committed bundle: `python -m autopsy demo` exits 0 and prints the structure
above from `store/autopsy.rl`, while the bundle's sha256 moves and its rows do not — opening the store
rewrites Relate's internal naming, which is why `verify` compares normalized rows
(`odd/tasks/m7-reopen.md:157-164`). Three consecutive `build` runs over the file answered 80 nodes and
128 relationships each and three different digests, so the header above quotes the bytes this
revision carries, not a constant. The header reads `store: store/autopsy.rl (bundle)`,
`store sha256: f40f6eab… — nodes 80, relationships 128`, `relate: v1.3.0 · generated by autopsy
0.0.0`, the eleven committed traces and `retrieval: hybrid:0.7lex+0.3vec · k=5 · lexical:tf-idf ·
k=5 · svd=128`. Query 1 with `decision_id=d1` answers one row in Q1A (`doc-poison#0`,
`corpus/refunds.md`, `context`, `s1, s11, s2, s5, s6, s7`) and one in Q1B (`2`,
`Session → Chunk → Decision`, `READ → INFLUENCED`); Query 2 with `document_id=doc-poison` answers
one row (`doc-poison`, `corpus/refunds.md`, `s1, s11, s2, s5, s6, s7`, `2`, `2`); Query 3 answers
four rows, one per verdict class: `UNSUPPORTED:does_not_cover` (`d9`), `UNSUPPORTED:no_policy`
(`d3`), `UNSUPPORTED:policy_inactive` (`d10`) and `VIOLATES:amount_exceeds` (`d8`).

Every rendering rule above is either enforced by code a test drives, or declared:

- **The Cypher is loaded, never copied.** `autopsy.queries.load` reads the file the statement ran
  from, and `tests/test_report.py::test_every_statement_is_printed_verbatim_from_the_catalogue`
  compares the printed block with `queries/`.
- **Fixed section order, `_no rows_` for an empty answer.**
  `test_demo_prints_the_three_sections_in_the_fixed_order` pins the order;
  `test_an_empty_result_prints_no_rows_instead_of_dropping_the_section` pins the empty case against
  an empty row set, in memory.
- **Provenance from `relate info --json` and the bundle's bytes.**
  `test_the_header_reports_provenance_from_the_committed_bundle` reads the counts and the hash
  independently, and `test_demo_leaves_the_bundle_byte_identical` hashes the file on both sides.
- **No thousands separator, `—` for an absent amount.**
  `test_an_absent_amount_and_an_empty_policy_list_print_an_em_dash` covers an absent amount and an
  empty policy list on an in-memory row that carries neither.
- **Reading lines are one sentence and state only what the table shows.** Declared, not verified: no
  test can prove a sentence true of data it does not read.
- **The `## Unverified` section is mandatory, from a fixed list in the code.**
  `test_the_unverified_section_lists_every_declared_gap` asserts the rendered section against
  `report.UNVERIFIED`, so a line cannot disappear because someone tidied the output.
- **Exit 0 on success, three distinct failure messages.**
  `test_a_missing_bundle_is_its_own_message`,
  `test_a_store_that_is_not_a_bundle_is_a_version_mismatch` and
  `test_a_failed_write_is_its_own_message` name the three: `MissingStore`, `StoreMismatch`,
  `WriteFailure`.

`python -m autopsy verify` closes what §3.1 left open: it rebuilds the committed sources into a
temporary directory and compares normalized rows, printing `store/autopsy.rl: equal — 4 statements,
session provenance, 80 nodes and 128 relationships agree with a rebuild from the committed sources.`
and exiting 0,
without touching the committed bundle's bytes. A bundle rebuilt from a single session's trace is
reported as differing, with the node count named, and exits 1. Normalization removes row order and
the order inside a `collect(DISTINCT …)` cell and nothing else, which
`test_normalization_removes_order_and_nothing_else` and
`test_normalization_keeps_every_real_difference` pin in both directions. The demo and the check read
the same table, so the report and the verification cannot drift apart.

Three errata against the sample above, observed while rendering from the committed store:

1. The header says **27** nodes, not 26. `relate info -d store/autopsy.rl --json` reports
   `"node_count":27`, `"rel_count":34`; the sample's count predates the committed bundle.
2. The Query 1 sample table `| hop | node | label | evidence |` cannot be produced from
   `queries/q1b_chain.cypher`, which projects `session_id`, `chain` (labels), `edges` (types) and
   `hops` — no node ids, and no prose evidence cell. M3 is closed over that projection, so the
   report renders the columns the statement returns: Query 1 prints two blocks, Q1A with
   `| chunk | document | witness | sessions |` and Q1B with `| hop | labels | edges |`. Rewriting a
   delivered query to fit an illustrative sample would reopen a closed milestone for a cosmetic
   column.
3. The Query 3 sample rows were illustrative for one milestone and are the committed store's
   again: M4's sessions answered exactly `{d3}` with `UNSUPPORTED:no_policy`, so those rows were
   marked as illustrative. T2 of `odd/tasks/data-mass.md` added the documents and the rules that
   give the query one decision per verdict class, so the table above is now what the store answers —
   `UNSUPPORTED:does_not_cover` (a euro chargeback against a USD ceiling),
   `UNSUPPORTED:policy_inactive` (the only credit rule is retired) and `VIOLATES:amount_exceeds` (a
   6000 EUR refund above both refund ceilings) beside `d3`'s `UNSUPPORTED:no_policy`. The reading
   line is unchanged, because it states what the table shows.

Decisions taken inside the milestone, each recorded in `odd/tasks/m4-demo.md`:

- **S6** — the report renders the columns the committed statements actually return, not the
  sample's.
- **S7** — `demo` and `verify` take no flags and resolve repository-relative paths; the functions
  behind them take optional paths so a test can point at a fixture without a flag.
- **S8** — the third distinct message is a declared store contract, not a guess:
  `layout == "bundle"` and `format_version == 5`, observed on `relate` v1.3.0 against the committed
  bundle, so a directory store is a mismatch instead of a report whose header lies about "(bundle)".
- **S9** — the retrieval line is read from the committed traces' `strategy` and `k` plus
  `graph.EMBEDDING_DIM`, so a change to either side fails a test instead of leaving a report that
  claims what the build does not do.
- **S11** — the bundle takes an exclusive lock, so every access is sequential: four statements in
  `demo`, four per store in `verify`, never two processes at once.

What §7 still does not establish: nothing about concurrent access, which the store forbids rather
than supports (S11). Every row of the sample above is the committed store's.

---

## Traceability

| Section | Source |
| --- | --- |
| 0 | probes against `relate` v1.3.0 on throwaway stores; commands quoted inline |
| 1 | `PLAN.md` §7.1; D9 layout; §III |
| 2 | `PLAN.md` §7.2; `CONSTITUTION.md` §II, §V |
| 3 | `PLAN.md` §7.3, M2.2, M3; `CONSTITUTION.md` §I, §III |
| 4 | `PLAN.md` §7.4, M1, R10; `CONSTITUTION.md` §V, §VI |
| 5 | `PLAN.md` §7.5, D3, §3.1 |
| 6 | `PLAN.md` §7.6, D1, R2, R4; `CONSTITUTION.md` §3 |
| 7 | `PLAN.md` §7.7, M4; `CONSTITUTION.md` §I, §VII |

Decisions taken by the human on 2026-11-26 for this document: content-hash document identity;
fixed-window shared chunks; `INFLUENCED` as `Chunk → Decision` with a closed witness enum and a
`session_id`; the four policy verdicts with `VIOLATES` as its own category; the CLI-behind-a-seam
builder; the eight-step trace taxonomy with the retry as its own step; redact-by-key plus
reject-personal-data; `0.7/0.3` hybrid with `k=5` and no threshold; the report structure with inline
Cypher; the viewer declared out of scope with a minimal stretch design; the six structural
invariants. They are recorded here so a later reader can judge whether they still hold.
