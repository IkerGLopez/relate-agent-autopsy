# M7 — Submission

Feature branch `docs/m7-submission`, fast-forwarded onto `main` at `94f3a8c` before this document was
written. Plan authority: `PLAN.md` §3 M7 and §3.1; constitutional authority: `CONSTITUTION.md` §4
(Evidence, Closure), §5 (Governance) and principles I, IV, V and VII; design authority: none — M7
changes no schema, no query, no report and no store byte. This document is the specification a worker
reads; it quotes rather than restates.

Two of M7's five outcomes are the human author's and no agent step can manufacture them: the video
(OW14) and the Devpost filing (OW15). This document marks each one's evidence as pending until it
exists, and the closure record names it as a declared gap if it never arrives. A plausible-looking
result is not evidence (`CONSTITUTION.md` §1).

## Specs

- **S1** — Code freeze, verbatim (`PLAN.md` §3 M7 DoD 1): "Code freeze Thu 10 Dec 18:00 CET: after
  that, no source change without the human's explicit approval." Operationally: from that instant no
  path under `src/`, `tests/`, `queries/`, `corpus/`, `policies/`, `traces/`, `store/` or `viewer/`
  may change without an explicit approval recorded in `PLAN.md` §8, naming who approved and what. A
  documentation file is not source, but a post-freeze edit to one is still booked with its
  authorisation — it is the record the judges read, and an unlogged edit there is the same defect as
  an unlogged source change.
- **S2** — Regeneration on the submitted commit, verbatim (DoD 2): "The committed store is the one the
  committed traces regenerate (verified by `autopsy verify` on the exact commit being submitted)."
  Operationally: `uv run python -m autopsy verify` runs on the frozen commit, on a clean tree, with
  `relate serve` stopped (a running server holds the bundle's exclusive lock, `README.md` "The
  viewer"); the sha256 of `store/autopsy.rl` is recorded before and after and must not move; and the
  commit id verified is the commit the submission names, not "the branch".
- **S3** — The video, verbatim (DoD 3): "Video shows the three queries live against the committed
  store, without editing out a failure." **Owner: the human author (OW14).** The three queries are
  the four statements of `queries/` grouped as the report groups them (Q1A, Q1B, Q2, Q3); "live
  against the committed store" means the committed bundle, not a rebuild; "without editing out a
  failure" means a failure that happens is shown. No agent observation can stand in for this
  evidence, and none is claimed.
- **S4** — The filing, verbatim (DoD 4): "Submission filed before Fri 11 Dec 12:00 CET — 15 hours
  before the hard close." **Owner: the human author (OW15).** The deadline in
  `CONSTITUTION.md` §1 is 2026-12-11, 18:00 PST; the target is 15 hours of margin before it. The
  repository can record that the filing happened, and cannot produce it.
- **S5** — The closure, verbatim (DoD 5): "Closure recorded as *implemented and verified* or *closed
  with gaps* (§4), never blurred." Operationally: `PLAN.md` §5's row for principle VII carries one of
  the two outcomes and its justification names the checks that ran, the commit they ran on and every
  claim that stayed unverified. No third wording, no "mostly done".
- **S6** — Principle VII, verbatim (`CONSTITUTION.md` §2): "A claim carries a check that could fail.
  Green tests, agreement between agents and tidy completion summaries are not human acceptance, and
  evidence produced for a different candidate or a different environment does not certify this one."
  Operationally: every number written into `README.md`, `PLAN.md` or this document in M7 is observed
  on the commit it is written against, re-run rather than remembered; a count carried over from an
  earlier commit is labelled historical or replaced.
- **S7** — The cut order, verbatim (`PLAN.md` §3.1): "Never cut: the committed store, the three
  mandatory queries, the four §4 test blocks, the sanitizer, the README reproduction path, the video,
  the submission. Below that line the outcome is **closed with gaps** with the gap named, not a
  degraded claim of success." Operationally: M7 has nothing left to cut — the cut list governs M6's
  stretch items, and both were already resolved (OW16 closed with its gap declared, OW17 cut). What
  M7 can still lose is the video or the filing, and losing either makes the closure *closed with
  gaps*, never a smaller success.
- **S8** — Evidence, verbatim (`CONSTITUTION.md` §4): "Record what was checked, on which candidate
  and environment, and what remains unverified." Operationally: the environment line M7 quotes is
  WSL2 (`Linux 6.6`), Python 3.12.3, uv 0.12.14, `relate` v1.3.0, repository at the frozen commit
  with a clean tree; any other platform is unverified and said so.
- **S9** — The human's decision on where the closure record lands, verbatim: "Cierre pre-freeze +
  addendum post-freeze con mi aprobación" — the option whose text was "El commit 3 se congela
  declarando video y Devpost como pendientes; después del envío autorizás explícitamente un commit
  docs-only que pega la evidencia y cierra el principio VII como implemented and verified. Es el
  único camino que termina en verified." Operationally: the pre-freeze commit records the closure with
  S3 and S4 **declared pending**; if the human author supplies the two pieces of evidence and
  explicitly authorises it, exactly one documentation-only commit appends them and may then move
  principle VII to `implemented`. Without that authorisation the record stands as written.
- **S10** — Delivery, verbatim (`AGENTS.md` "Branches and commits" and `CONSTITUTION.md` §4): "No
  push, no pull request, no merge", and "Commit, push, pull request, merge and release are the human's
  decisions, and a review outcome never authorizes delivery." Operationally: M7 commits land on
  `docs/m7-submission` and stop there; the merge to `main` and the push are offered as evidence and
  never performed unasked.

## Tasks

| ID | Task | Specs | Route | Commit |
| --- | --- | --- | --- | --- |
| T1 | Write this document: the ten specs above, the task table and the log, with OW14 and OW15 marked as the human's pending evidence. | S1–S10 | parent, inline | `docs(m7): write the submission feature document` |
| T2 | Register this session in `PLAN.md` §8 as L20, with the human's request quoted verbatim, the baseline re-observed on the branch, and the CI run `47095758160` anchored in L19's evidence. | S6, S8 | parent, inline | same commit as T1 |
| T3 | Correct `README.md`'s "Source paths are recorded as spelled" bullet: OW20 closed it on 2026-12-01 and the bullet still describes the pre-fix behaviour. The check that refutes it is a build with relative arguments and one with absolute arguments compared field by field. | S6, S8 | parent, inline | `docs(m7): retire the source-path bullet OW20 already closed` |
| T4 | Write the freeze checklist into `PLAN.md` §3 M7 and restate §4's OW14/OW15 rows with owner, target and the evidence each one still owes. | S1, S3, S4 | parent, inline | `docs(m7): book the freeze checklist and the two human-owned items` |
| T5 | Run the final verification on the frozen commit and record it: `verify`, the bundle's sha256 before and after, the suite, the commit id and the environment. | S2, S8 | parent, inline | `docs(m7): record the verification of the frozen commit` |
| T6 | Record the closure in `PLAN.md` §5 for principle VII, in the wording S5 allows, with S3 and S4 pending until S9's addendum exists. | S5, S6, S9 | parent, inline | same commit as T5 |

Tasks T1–T6 are documentation only. No task in M7 changes `src/`, `tests/`, `queries/`, `corpus/`,
`policies/`, `traces/`, `store/` or `viewer/`; if one turns out to need it, S1 applies and the work
stops until the human author says otherwise. Risk for every commit in this milestone: `none` — the
change is prose, and no behaviour that a test could pin changes. The one check T3 owes is a build
comparison, not a new test: prose is not executable, and a test that pinned a sentence would pin the
wrong thing.

## Log

- **L1 (2026-12-03)** — Human's request, verbatim:

  > Repo: D:\dev\relate-hackathon-2026 (desde WSL: /mnt/d/dev/relate-hackathon-2026).
  > Repo hosteado en Windows, terminal en WSL: usá `git.exe`, NUNCA `git`.
  >
  > Antes de tocar nada, leé en este orden (§4 de CONSTITUTION.md):
  > CONSTITUTION.md → PLAN.md → DESIGN.md → AGENTS.md.
  > Después, en PLAN.md: §3 M7, §3.1 (qué se corta primero), §4 (OW14, OW15, OW22) y §5 (principio VII).
  >
  > ESTADO REAL, observado hoy (2026-12-03) y no deducido:
  > - main en 94f3a8c, pusheado y en sync con origin. CI run 47095758160: success, 16s.
  > - uv run pytest -q → 219 passed. autopsy verify → equal (4 statements, session
  >   provenance, 27 nodos, 34 relaciones). sha256 store/autopsy.rl =
  >   8a5c003239c845142d981373525b69955f8e8de4bfdf743609eeb285a609fe95, intacto.
  > - M0–M6 cerrados. M6 cerró con una brecha declarada: el panel Q1B del viewer se
  >   lee mal y reabrirlo es rediseño, no fix. OW22 (el Unverified de demo decía que
  >   el viewer estaba fuera de alcance) cerrado en 4264274.
  > - Rama de M7: docs/m7-submission. Ya existe y está mergeada en main; seguí ahí.
  >
  > OBJETIVO DE ESTA SESIÓN: M7 — Submission (PLAN.md §3 M7).
  > Definition of done, textual de §3 M7:
  > 1. Freeze de código jueves 10 dic 18:00 CET. Después, ningún cambio de fuente sin
  >    aprobación explícita del humano.
  > 2. El store commiteado es el que regeneran las trazas commiteadas, verificado por
  >    autopsy verify sobre el commit exacto que se envía.
  > 3. El video muestra las tres queries en vivo contra el store commiteado, sin
  >    editar un fallo.
  > 4. Devpost enviado antes del viernes 11 dic 12:00 CET (15 h de margen).
  > 5. Cierre registrado como "implemented and verified" o "closed with gaps", nunca
  >    difuminado.
  >
  > QUÉ YA ESTÁ HECHO — no lo rehagas:
  > store regenerable y verificado, README corregido (status M0–M6, conteo real, G5,
  > brecha de Q1B declarada), PLAN §8 al día hasta L19, sin contradicciones conocidas
  > entre README/PLAN/DESIGN, demo sin afirmaciones falsas.
  >
  > QUÉ FALTA Y DE QUIÉN DEPENDE:
  > - Humano: OW14 (video) y OW15 (Devpost). No inventes evidencia de ninguno de los
  >   dos: si no existe, se declara como brecha en el registro de cierre.
  > - Agente: odd/tasks/m7-submission.md, que todavía NO existe. Escribilo primero,
  >   como spec (header, Specs S# con el pedido verbatim, Tasks, Log), con los huecos
  >   de video y Devpost marcados como pendientes de evidencia humana. Después el
  >   registro de cierre en PLAN §8 y §5 (principio VII, que se cierra en M7), y la
  >   verificación final sobre el commit congelado.
  > - Si en el primer commit anotás el CI run 47095758160 en la evidencia de L19, ese
  >   cabo queda atado.
  >
  > REGLAS DE ESTA CASA QUE MUERDEN:
  > - PLAN.md, README.md, DESIGN.md, AGENTS.md y los .py son CRLF al 100%. Un writer
  >   que emita \n ensucia el diff entero. Verificá con:
  >   python3 -c "s=open('PLAN.md',newline='').read(); print(s.count(chr(10)), s.count(chr(13)+chr(10)))"
  >   y esperá los dos números iguales.
  > - uv y relate no están en PATH: export PATH="$HOME/.local/bin:$PATH".
  > - relate serve toma lock exclusivo sobre store/autopsy.rl: con el server levantado
  >   ~22 tests de test_verify.py fallan con "storage locked". Paralo antes de testear.
  > - Re-corré la suite antes de citar cualquier número: los conteos viejos en PLAN y
  >   README son históricos por commit, no están mal.
  > - No pushees, no abras PR, no mergees y no reescribas historia sin pedido explícito
  >   del humano en esa sesión.
  >
  > CÓMO TRABAJAR: ODD. Tarea grande → odd/tasks/m7-submission.md antes de escribir
  > nada, después implementación tarea por tarea. Test-first donde haya comportamiento.
  > Commits por unidad revisable (~400 líneas), Conventional Commits, código + tests +
  > docs en el mismo commit.
  >
  > EMPEZÁ ASÍ: leé las secciones, mirá el estado real con git.exe log/status, y decime
  > qué queda de verdad, qué depende de mí y tu propuesta de orden — antes de escribir
  > una sola línea.

  Reading protocol reported `read`: no conflict between the request and
  `CONSTITUTION.md`. The instruction "no rehagas" was checked against the repository rather than
  trusted: the store regenerates, the README carries M0–M6 and `219 passed`, and OW22 is closed in
  `4264274`.

- **L2 (2026-12-03)** — One correction to the request's own premise, and one gap the request believed
  closed. The premise "sin contradicciones conocidas entre README/PLAN/DESIGN" is not true today:
  `README.md`'s unverified list still says "`build` stores the corpus and trace arguments it was
  given, so a rebuild with an absolute `--corpus` path answers with an absolute `document_path`",
  which OW20 closed on 2026-12-01 by moving the declaration into the corpus front matter and the
  trace (`trace_version` 2). It is a prose defect, booked as T3 with its own executable check rather
  than a quiet deletion.

- **L3 (2026-12-03)** — Baseline re-observed on this branch, after the fast-forward to `94f3a8c`
  (WSL2, Linux 6.6, Python 3.12.3, uv 0.12.14, `relate` v1.3.0, clean tree, no `relate serve`):
  `uv run python -m autopsy verify` → `store/autopsy.rl: equal — 4 statements, session provenance,
  27 nodes and 34 relationships agree with a rebuild from the committed sources.`, exit 0;
  `uv run pytest -q` → **219 passed**, exit 0, 86.18s; `sha256sum store/autopsy.rl` →
  `8a5c003239c845142d981373525b69955f8e8de4bfdf743609eeb285a609fe95` before and after the suite, so
  the run never touched the deliverable. The human author's figures from L1 are therefore reproduced
  rather than inherited, which is what S6 asks and what "re-corré la suite antes de citar cualquier
  número" means operationally.

- **L4 (2026-12-03)** — T3's check, run before the prose was touched. Two builds from identical
  sources, one with relative arguments and one with absolute ones, into a temporary directory
  (`/tmp/tmp.XlZAeG63yJ`): both exit 0 with `27 nodes … 34 edges`, and their manifests differ in
  exactly one field, `"store"` (`rel.rl` vs `abs.rl`), which OW21 declares: the manifest names its
  own bundle by file name. No `Document.path` or `Session.trace_path` differs, so the README bullet
  is false as written and OW20 is closed as `PLAN.md` §4 says.

- **L5 (2026-12-03)** — One finding about the CRLF rule, recorded because it changes what the check
  measures. `core.autocrlf` is `true` on this clone and there is no `.gitattributes`: the blobs in
  history are LF, and the working tree is CRLF because the checkout converts them. So the prescribed
  check (`s.count("\n") == s.count("\r\n")`) measures the working tree, not the committed bytes, and a
  writer emitting `\n` does not dirty the diff — `git status` stays clean, as the two temporary builds
  of L4 confirmed by writing nothing into the repository. The rule is still honoured for the four
  documents: every edit ends with the file renormalized to CRLF so the check reads equal, which is why
  the diff shows only the lines that changed.

- **L6 (2026-12-03)** — The commits this session produced, and what each one owns:

  | Commit | Task | What it owns |
  | --- | --- | --- |
  | `32aa0d5` | T1, T2 | this document (S1–S10, L1–L5), `PLAN.md` §8 L20, and the CI run `47095758160` anchored in L19. |
  | `3971fe8` | T3, T4, T5 | `README.md`'s retired source-path bullet, §3 M7's progress block, §4's restated OW14/OW15 rows, §5's ledger for principle VII, and the verification paragraph in L20. |
  | the commit after this line | T1 (log), record | L6 itself, and the attribution of the README hunk to `3971fe8`, whose message names the plan blocks but not that file. |

  **Why the split is not the three commits S1–S10 predicted.** T3's README edit and T4's plan blocks were
  in the working tree at the same time and `PLAN.md` is one file, so separating them would have needed
  interactive hunk staging in a repository whose text files are CRLF on disk and LF in the index. The
  unit that shipped is still reviewable — one documentation change with one rationale — but the commit
  message under-reports it, and that is corrected in `PLAN.md` §8 L20 and here rather than by rewriting
  a commit, because rewriting history is the human's decision and not a convenience for a tidy log.

  **What this milestone still owes, and it is not agent work on this date.** T6's closure outcome and
  DoD 2's verification belong to the freeze (Thu 10 Dec 18:00 CET): `verify`, the sha256 before and
  after, and the suite, on the exact commit that is submitted, with its id recorded. Between now and
  then the two human items decide what the closure may say — the video (OW14) against the frozen store
  and the Devpost filing (OW15) before Fri 11 Dec 12:00 CET. The record is written so that either
  outcome is one edit away and neither is assumed.
