# M2 — graph builder and structural invariants

Feature branch `feat/m2-graph-builder`, off `main`. Plan authority: `PLAN.md` §3 M2 and §5; design
authority: `DESIGN.md` §0, §1, §3, §6.3. This document is the specification a worker reads; it
quotes rather than restates.

## Specs

- **S1** — DoD 1: "`python -m autopsy build --traces traces/ --out store/autopsy.rl` exits 0 and
  reports node/edge counts." The counts printed on stdout are the ones `relate info -d
  store/autopsy.rl --json` reports afterwards. `store/` does not exist yet and the command creates
  the bundle; `clone` refuses an existing destination, so rebuilding removes the previous bundle
  inside the same process.
- **S2** — DoD 2, verbatim: "Structural-invariant tests pass: every step node reachable from its
  session; every `INFLUENCED` edge carries an observable marker (context inclusion or cited marker)
  and never an inferred rationale; no orphan nodes; shared document/policy/entity nodes are one
  node, not per-session copies (§III)." Operationally, `DESIGN.md` §5 states each invariant query
  "returns **zero rows** on a correct store": I1 reachability, I2 no label-less node, I3 no orphan,
  I4a `witness` in the closed enum, I4b a `context` witness was actually read by the witnessing
  session, I4c witness session equals the decision's own session, I5 one node per identity key for
  `Document`/`Policy`/`Entity`, I6 every decision has exactly one `Effect`, plus the demo extras D1
  (the retry is visible) and D2 (a shared node is counted once).
- **S3** — DoD 3: "Two consecutive builds produce identical normalized query results (determinism
  check, per §2)." `PLAN.md` §2: "Determinism is verified by query-result equality, not by byte
  equality of the `.rl` binary." The normalized probe is the per-label and per-type counts plus the
  six invariant queries plus the per-session step counts.
- **S4** — DoD 4: "An `INFLUENCED` edge with no mechanical basis is rejected by the builder, with a
  test proving the rejection." `DESIGN.md` §3 makes the witness a closed enum of exactly two
  observations: "chunk id present in the `context_chunk_ids` of the `model_call` step that produced
  the decision" and "the literal marker `[[<chunk_id>]]` present in that step's output". A
  candidate with neither, with a `cited` marker whose chunk that session never retrieved, or with
  any other witness value, aborts the build; the builder never silently drops the edge.
- **S5** — Human decision `1a` (this session): `Policy` nodes are **declared data**, not parsed
  prose. `policies/policies.json` carries one entry per rule with the properties §1.2 gives the
  node — `policy_id`, `title`, `effect_kind`, `max_amount` (int), `currency`, `status` — plus
  `chunk_id` and `text_sha256`. The builder requires the chunk to exist in `corpus/` and the digest
  to match the recomputed one, exactly as a trace's `returns[]` is checked, so a document edit
  invalidates the build instead of leaving a rule silently out of date. `STATED_IN` points at that
  chunk. A policy stated in a chunk no session read fails the build: the node would not be
  reachable from a `Session`, and I1 would fail inside the artefact. A `retired` policy keeps its
  `STATED_IN` edge and authorizes nothing.
- **S6** — Human decision `2a`: `Entity` nodes are derived mechanically from `effect.target_ref`.
  Frozen rule: `entity_key` is the `target_ref` verbatim, `kind` is the prefix before the first
  `:`, `name` the remainder; `MENTIONS` runs `Decision → Entity` for the entity named by **that
  decision's own** `Effect`, with `role: affected`. Only entities an effect names exist.
- **S7** — Human decision `3a`, `DESIGN.md` §6.3: `chunk.embedding` is TF-IDF followed by
  `TruncatedSVD(n_components=128, random_state=1729)`, L2-normalised, stored as a plain float list
  (not `vector()`), and a dimension other than 128 fails the build. Vectors are computed over
  **every** chunk of the loaded corpus, not only the referenced ones, so the TF-IDF vocabulary does
  not change when a trace starts citing another document.
- **S8** — Human decision `A · grabar el veredicto en la flecha`: `AUTHORIZES` carries
  `covers: true|false`, so the store itself distinguishes "no rule exists" (no edge) from "a rule of
  this kind exists and does not reach" (`covers:false`). Covering rule: same `kind` as the decision's
  `action`, same `currency` as the effect, and `effect.amount <= policy.max_amount`. This is the one
  amendment to `DESIGN.md` §1 M2 makes, and it is recorded there with the reason.
- **S9** — `DESIGN.md` §1: ten node labels with the identity keys `session_id`, `task_id`,
  `content_hash`, `chunk_id`, `retrieval_id`, `call_id`, `decision_id`, `effect_id`, `policy_id`,
  `entity_key`; thirteen relationship types with the directions the table gives; `chunk_id` is
  `<doc_id>#<ordinal>`; `Document`/`Chunk` are materialized only when a step references them, because
  an unreferenced document would be an orphan (I3). §0: the DDL is the 12 statements already
  verified under `--safe`; the canonical artefact is the single-file bundle `store/autopsy.rl` and a
  native directory is build scratch only.
- **S10** — `AGENTS.md`: the suite "must pass on a machine with **no `relate` binary and no
  network**"; a test that needs the CLI "either skips or drives a stand-in process". Conventional
  Commits, one reviewable unit (~400 authored lines) with its tests and its documentation, no push.
  `DESIGN.md` §0: a harness caps stdout at 100 rows, so reads pass `--max-rows 0`; no `MERGE` with a
  null property, and never pre-create the store directory.

## Rules frozen by this document (they also land in `DESIGN.md` §1)

1. **Witness association.** The witnessing step of a decision is the `model_call` step immediately
   preceding that decision in the trace's `steps` order, within the same session. No preceding
   `model_call` means no `INFLUENCED` edge can be derived for that decision, which is legal.
2. **`READ`.** `Session → Chunk` is derived from the `returns[]` of that session's retrievals: what
   was returned was read. This is the same source that produces `RETURNED`, and it is what makes I4b
   checkable rather than circular.
3. **`RETURNED`.** `rank`, `score`, `lexical` and `vector` are copied from the trace's own
   `returns[]`, which the schema requires in full. Nothing is computed, nothing is invented, and a
   property is never written as `null`.
4. **Covering criterion** as stated in S8. No decision in the demo traces is `non_covering`; the
   branch is defined and pinned by a synthetic unit test, not by editing the approved M1 narrative,
   because `corpus/shipping-faq.md` states no rule on purpose.
5. **Currency** is compared verbatim; `max_amount` is a JSON number, never a string.

## Tasks

| ID | Task | Spec | Route | Commit |
| --- | --- | --- | --- | --- |
| T1 | `policies.py` + `policies/policies.json`: declared rules, digest-verified against the corpus; `tests/test_policies.py` | S5 | inline | `18dad72`, `a559816` |
| T2 | `graph.py`: the ten labels, the thirteen types, derivation rules 1–5, digest checks, provenance rejection; `tests/test_graph.py` | S4 S6 S8 S9 | inline | `bee9ff7` |
| T3 | `embed.py`: TF-IDF + seeded SVD, 128 dims, L2, whole-corpus vocabulary; `tests/test_embed.py` | S7 | worker | `b2ebfae` |
| T4 | `build.py` (`statements()` pure, `write()` via the seam), `store.py` extensions (`clone`, safe batch, counts), `build` CLI flags and help; `tests/test_build_store.py`, `tests/test_cli.py` | S1 S9 S10 | worker + inline | `2aea33e`, `8a38af8` |
| T5 | `tests/test_invariants.py`: I1–I6, D1, D2, determinism probe; skip without the binary | S2 S3 | worker | `b41d741` |
| T6 | Build and commit `store/autopsy.rl` from the committed traces, with the exact command in the commit body | S1 | inline | `894b893` |
| T7 | Close M2 in `PLAN.md` and accept `DESIGN.md` §1 with the amendments and the two errata | S1–S10 | inline | this commit |

## Log

- **L1 (2026-11-30)** — Human's request, verbatim: *"Vamos a ir con M2. Dime qué se va a hacer y cómo
  se va a hacer."* Answered read-only first: what M2 delivers and how, plus the three gaps
  `DESIGN.md` leaves open (Policy source, Entity source, embeddings timing).
- **L2 (2026-11-30)** — Human's decisions, verbatim: *"1a, 2a, 3a, 4a"*. Read against the options
  presented: Policy from a declared file (S5), Entity derived from `effect.target_ref` (S6),
  embeddings inside M2 (S7), and the narrative written for approval before any code (which is this
  document plus the plan text the human read).
- **L3 (2026-11-30)** — Human asked *"Dime qué debo decidir y explícamelo en humano."* One decision
  was still open and one was withdrawn as not the human's to take: the verdict on `AUTHORIZES`.
  Human chose verbatim *"A · grabar el veredicto en la flecha"* (S8). The `non_covering` demo case
  was withdrawn because the M1 narrative and `corpus/shipping-faq.md` were written on purpose so
  that no rule exists for `s3`; adding one would author a rule the document does not state, and with
  three fixed sessions the demo can carry one branch, not both (rule 4).
- **L4 (2026-11-30)** — Agent-owned rules recorded in this document rather than asked: witness
  association (rule 1), `READ` from `returns[]` (rule 2), `RETURNED.rank` 0-based and no invented
  scores (rule 3), the covering criterion (S8), currency compared verbatim (rule 5), and the
  `MENTIONS` role `affected`. The 5000 EUR ceiling is transcribed from `corpus/refunds.md`, not
  invented, and the digest binds it to that text.
- **L5 (2026-11-30)** — Closed; T1–T6 landed as `18dad72`, `a559816`, `bee9ff7`, `b2ebfae`,
  `2aea33e`, `8a38af8`, `b41d741`, `894b893`. Three corrections recorded rather than left in place:
  - Rule 3 above claimed `RETURNED` would carry no `score`, `lexical` or `vector`; it was written
    from a filtered read of the traces. `traces.py` requires all four in `returns[]` and the
    committed traces carry them, so the rule now copies them and the declared gap is withdrawn.
  - S5's field list predated a full read of `DESIGN.md` §1.2's `Policy` row; `a559816` aligned the
    module with `policy_id`, `title`, `effect_kind`, `max_amount` (int), `currency`, `status`.
  - Two errata against `DESIGN.md` came out of the invariant work and live in §1.4.1: "each returns
    zero rows" is false for the count-shaped queries (I2, I3, I4a answer one row holding 0), and
    Relate's parser rejects the `--` comment lines the document uses.
  - Delegation: T3, T4's writer and T5 ran as workers; T1, T2, T4's CLI and the closure ran inline.
    The context backstop fired at ~155k tokens, which is what moved the last three units out.
