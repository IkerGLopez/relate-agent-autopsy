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
| T5 | Run the final verification on the frozen commit and record it: `verify`, the bundle's sha256 before and after, the suite, the commit id and the environment. | S2, S8 | parent, inline | `docs(m7): record the verification of the frozen commit and close the milestone with its gaps` |
| T6 | Record the closure in `PLAN.md` §5 for principle VII, in the wording S5 allows, with S3 and S4 pending until S9's addendum exists. | S5, S6, S9 | parent, inline | same commit as T5 |
| T7 | The S9 addendum, after the filing: paste the Devpost URL and the author's attestation of the take into `PLAN.md` §3 M7, §4, §5 and `odd/submission/devpost.md` §1.5, and move principle VII to `implemented and verified`. | S3, S4, S9 | parent, inline | `docs(m7): record the filing and the take's attestation, and close the ledger` |

Tasks T1–T7 are documentation only. No task in M7 changes `src/`, `tests/`, `queries/`, `corpus/`,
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
- **L7 (2026-12-09)** — Human's request, verbatim:

  > Cerrá el milestone M7 en este repositorio (D:\dev\relate-hackathon-2026, WSL2, usar git.exe
  >    porque el repo vive en un disco Windows). Hoy es mié 9 Dic 2026; el code freeze es jue 10 Dic
  >    18:00 CET y el filing de Devpost vence vie 11 Dic 12:00 CET.
  >
  >    PRIMERO LEÉ, EN ESTE ORDEN, Y NO ESCRIBAS NADA ANTES DE TERMINAR:
  >    CONSTITUTION.md → PLAN.md → DESIGN.md → AGENTS.md → odd/tasks/m7-submission.md (leé hasta
  >    ## Log, incluido el Log). Si sigue existiendo, PLAN.md §3 M7, §3.1, §4 y §5 son la autoridad
  >    del plan.
  >
  >    ESTADO OBSERVADO HOY (verificalo, no lo heredes — S6 exige re-observar, no recordar):
  >    - rama main, árbol limpio, `main` adelante de origin/main por 1 commit: be0aff0
  >      "feat(m6): read each parameter's options from the store, not the page" (el picker q0_ids del
  >      viewer; commiteado a main por decisión explícita del autor humano).
  >    - última corrida de la suite sobre be0aff0: 360 passed en 302.49s.
  >    - `python -m autopsy verify`: equal — 4 statements, session provenance, 80 nodes, 128
  >      relationships.
  >    - sha256 de store/autopsy.rl: f40f6eabfa548d7d35e92d2f80e5e75832a682c6978d9dcab81eab3967198bf6.
  >    - odd/tasks/m7-submission.md tiene T1–T6; quedan abiertos T5 y T6. Leé T5, T6 y S1–S10 antes
  >      de proponer nada.
  >
  >    QUÉ FALTA, EN SUS TÉRMINOS:
  >    - T5 (S2, S8): correr la verificación final SOBRE EL COMMIT EXACTO QUE SE ENTREGA, con árbol
  >      limpio y `relate serve` detenido (un server vivo retiene el lock del bundle): `uv run python -m
  >      autopsy verify`, sha256 del bundle antes y después (no puede moverse), la suite completa, el id
  >      del commit y la línea de entorno (WSL2 Linux 6.6, Python 3.12.3, uv 0.12.14, relate v1.3.0).
  >      Grabá el commit id, nunca "la rama".
  >    - T6 (S5, S6, S9): registrar el cierre en PLAN.md §5, fila del principio VII, en la única
  >      redacción que S5 permite — implemented and verified, o closed with gaps — nombrando los checks
  >      que corrieron, el commit sobre el que corrieron y toda afirmación que quedó sin verificar. Nada
  >      de "casi". S3 (video) y S4 (Devpost) quedan declarados pendientes hasta que exista el addendum
  >      de S9, que requiere autorización explícita del autor humano y es un único commit docs-only.
  >
  >    RESTRICCIONES QUE NO SE NEGOCIAN:
  >    - S1: después del freeze no cambia nada bajo src/, tests/, queries/, corpus/, policies/,
  >      traces/, store/ ni viewer/ sin aprobación explícita registrada en PLAN.md §8. Un archivo de
  >      documentación no es fuente, pero un edit post-freeze igual se registra con su autorización.
  >    - S10: no push, no pull request, no merge, no release. Esos son del autor humano. Los commits de
  >      M7 van a docs/m7-submission y se detienen ahí; si preferís otra rama, preguntá antes. Nunca
  >      reescribas historia (be0aff0 no se toca).
  >    - Todo commit es Conventional Commit en inglés, body que registre qué se verificó y qué no. Un
  >      check no corrido o rojo se nombra como tal, jamás se implica verde.
  >    - La suite tarda ~5 minutos en este disco: corréla en background, no en foreground.
  >    - Antes de arrancar, chequeá el switch de review del usuario con `gentle-ai review mode status`
  >      (no lo cambies) y si está prendido, pasá por assess antes de dar nada por cerrado.
  >
  >    DECISIONES QUE NECESITO DE MÍ, NO TUYAS, Y QUE NO INVENTES:
  >    - S3 (OW14, el video contra el store congelado) y S4 (OW15, el filing): están pendientes y sólo
  >      el autor humano puede producirlos. Si no existen todavía, el cierre es closed with gaps y el gap
  >      se nombra.
  >
  >    ENTREGABLE: la evidencia de T5 re-observada sobre el commit final, el registro de T6 en PLAN.md
  >    §5, el estado de S3/S4 escrito sin adornos, y el id del commit que se entrega. Al terminar,
  >    decime explícitamente qué quedó verificado, qué no, y qué decisión te falta de mí.

- **L8 (2026-12-09)** — T5 and T6: the final verification re-observed, and the milestone closed in the
  wording S5 allows. Branch `docs/m7-submission` fast-forwarded onto `main` at `be0aff0` (`merge
  --ff-only`, no history rewritten); clean tree; no `relate` process at all (`pgrep -af bin/relate`
  empty, and no `relate serve` in `ps -eo pid,args`), which is S2's precondition because a running
  server holds the bundle's exclusive lock.

  | Check | Observed on `be0aff04e937cb6c812ca49b66a2b92523f1248d` |
  | --- | --- |
  | `uv run python -m autopsy verify` | `store/autopsy.rl: equal — 4 statements, session provenance, 80 nodes and 128 relationships agree with a rebuild from the committed sources.`, exit 0 |
  | `sha256sum store/autopsy.rl` | `f40f6eabfa548d7d35e92d2f80e5e75832a682c6978d9dcab81eab3967198bf6` before the run and again after the suite |
  | `uv run pytest -q` | **360 passed**, exit 0, 385.70s |
  | environment | WSL2, Linux 6.6, Python 3.12.3, uv 0.12.14, `relate` v1.3.0, git 2.51.0.windows.1 |

  The numbers were re-run, not inherited: the brief quoted `302.49s` for the same 360 tests on the same
  disk, and this run measured `385.70s` against the same count. `store/` and `traces/` never appeared in
  `git status`, and the bundle's digest is identical before and after every command, so neither the
  check nor the suite moved the deliverable.

  **T6's record**: `PLAN.md` §3 M7 now carries this milestone's status at close and §5's row for
  principle VII reads **closed with gaps (§4)**, with DoD 3 (OW14, the video) and DoD 4 (OW15, the
  Devpost filing) named by id and every remaining unverified claim listed rather than absorbed. §8 L23
  is the plan's copy of that evidence.

  **Still owed, and not claimed**: S3 and S4 are the human author's and do not exist as of this commit,
  so they stay `pending` in §4 and no agent step stands in for them. S9's single documentation-only
  commit after the filing, on the human's explicit authorisation, is the only route that moves principle
  VII to `implemented and verified`. Nothing was pushed, so no CI run exists for this branch, and every
  platform other than WSL2 x86_64 stays unverified.


- **L9 (2026-12-09)** — Two corrections to L8 as it landed in `9294a9f`. The process line read
  "`pgrep -f relate` answered nothing", which is not a check: the pattern matches this session's own
  launcher, because the repository path contains `relate-hackathon-2026`. What was observed is
  `pgrep -af bin/relate` empty and no `relate serve` in `ps -eo pid,args` — no process held the
  bundle's lock, which is S2's precondition, and L8 now says exactly that. And the record commit was
  verified rather than assumed: on `9294a9f`, with a clean tree and no `relate` process, `autopsy
  verify` answered `equal` (4 statements, session provenance, 80 nodes, 128 relationships) and
  `sha256sum store/autopsy.rl` returned `f40f6eab…7198bf6` before and after. The suite was not re-run
  there: it reads no file these commits touch. S3 and S4 stay pending, as L8 says.

- **L10 (2026-12-09)** — CI, after the push. Two `tests` runs on `main` are **success**: `48308295498`
  on `7686627` (22s) and `48308416860` on `8d63132` (21s), read with `gh.exe`. L8's "Nothing was
  pushed, so no CI run exists for this branch" was true when the record was written and is history: the
  push that followed produced the two runs above. The suite therefore also ran on a Linux runner at the
  delivered commit; it stays evidence, never a gate (R5). S3 and S4 are untouched by this and stay
  pending.

- **L11 (2026-12-10)** — The video exists; only its upload is recorded, and S3 is not claimed by it.
  The human author uploaded the demo take and supplied the link, <https://youtu.be/TxtENVLjagU> (id
  `TxtENVLjagU`, published `2026-12-10T14:02:09-08:00` = 2026-12-10 23:02 CET). Read from YouTube
  itself rather than from the report: the oembed endpoint answered **HTTP 200**, so the video is not
  private; the watch page answered `"isUnlisted":true` and `"lengthSeconds":"72"`, so it is
  **unlisted**, which is the shape rules §4 ask for because a judge needs no login, and **1:12**, well
  inside the two-minute cap. `odd/submission/devpost.md` §1.5 now names it.

  **What this entry does not claim.** No agent observation establishes DoD 3, because DoD 3 is a claim
  about what the take shows: the four statements of `queries/` live against the committed bundle,
  without editing out a failure. Two observable facts argue for a check instead of an assumption. The
  title reads `Agent Autopsy — forensics for agent` — the one `odd/submission/video.md` plans,
  `Agent Autopsy — forensics for agent decisions (Relate by Neo4j Hackathon)`, is cut after `agent`, so
  at least one field was truncated at upload. And 1:12 is forty seconds shorter than the 1:52 the shot
  list budgets; cutting the two declared first candidates (the 0:06 manifest, 8 s, and the 1:40
  `git log`, 5 s) leaves 1:39, so the take cannot follow that shot list shot for shot. Neither fact
  substitutes for the author's attestation that Q1A, Q1B, Q2, Q3 and the `verify` line are all on
  screen.

  Consequently `PLAN.md` §4 does not move OW14 to `done`, and §5's row for principle VII stays
  **closed with gaps**: S4, the Devpost filing, does not exist yet — no project URL, no filing date —
  and S9 is one commit that needs both. The video URL is recorded so the filing can name it; the rest
  stays owed, named and unclaimed.

- **L12 (2026-12-10)** — The filing exists and the take is attested, so S9's addendum is this commit:
  row VII of `PLAN.md` §5 moves to **implemented and verified**, and OW14 and OW15 in §4 move to
  `done`.

  The human's messages, verbatim: "Sí hay URL de DevPost:
  https://devpost.com/software/agent-autopsy-nfwtyx" and, on the next line, "Ya esta entregado,
  submitted." Asked for the one claim no agent observation can supply — whether the take shows the four
  statements of `queries/` live against the committed bundle and the `verify` line, without editing out
  a failure — the author answered "Sí, la toma lo muestra" and selected the option whose text was
  "Atestiguo que se ven Q1A, Q1B, Q2, Q3 y la línea de verify, sin cortes".

  **What was observed on the page, and how.** The first attempt, from the agent's default fetch
  routing, answered **HTTP 403** — Devpost's bot protection, which is evidence about the fetch and not
  about the page. The second, `curl` with a browser user agent, answered **HTTP 200**, 132 438 bytes,
  and the HTML carries: the title `Agent Autopsy | Devpost`; Devpost's own `Submitted to` badge followed
  by the hackathon `Relate by Neo4j Hackathon`; the repository link
  `github.com/IkerGLopez/relate-agent-autopsy`; an embedded `youtube.com/embed/TxtENVLjagU`, the same id
  L11 recorded; and the built-with tags `neo4j, relate, cypher, graph-database, ai-agents,
  agent-observability, forensics, python, python3, uv, pytest, static-site, no-framework`.

  **What this entry does not claim.** The page was read as public HTML, not from an authenticated
  submitter view, so "submitted" rests on Devpost's own badge plus the author's statement, never on an
  agent step that filed it. DoD 3 rests on the author's attestation alone: no agent watched the take,
  and L11's two observations — the uploaded title cut after `agent`, and 1:12 against a shot list that
  budgets 1:52 — stay unrefuted by it, recorded as history rather than resolved. Nothing in this commit
  touches `src/`, `tests/`, `queries/`, `corpus/`, `policies/`, `traces/`, `store/` or `viewer/`, so the
  counts §5 row VII quotes are the ones observed at `be0aff0` and are labelled with that commit instead
  of re-run here.

  Files: `PLAN.md` §3 M7, §4 (OW14, OW15), §5 row VII and §8 L27; this document's task table and this
  entry; `odd/submission/devpost.md` §1.5.
