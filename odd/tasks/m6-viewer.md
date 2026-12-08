# M6 — Stretch: the offline viewer (OW16)

Branch `feat/m6-viewer`, window Sun 6 Dec → Tue 8 Dec. Read this file until `## Log`.
The definition of done is §3 M6 of `PLAN.md` (gates G0–G8); this file is its task breakdown and evidence.

## Specs

S1. The DoD exists **before** anything starts, and the item is the viewer. L1 asks for exactly that,
    L2 ratifies the recommendation. Gates G0–G8 in `PLAN.md` §3 M6 are the DoD; this document may not
    weaken one of them, and a gate that fails is reported as failed.
S2. **G0** — a browser-runnable Relate build opens `store/autopsy.rl` read-only and offline from
    `viewer/`: the artefact named with its exact version, plus one query answered through it. No page
    code before this passes.
S3. **G1** — `viewer/package.json` carries that build and nothing else, with `pnpm-workspace.yaml`
    (`minimumReleaseAge: 1440`, `saveExact: true`), a committed `pnpm-lock.yaml`, and `packageManager`
    + `nodeVersion` pins. No bundler, no framework, no build step.
S4. **G2** — the four statements in `queries/` are embedded byte for byte, and `tests/test_viewer.py`
    fails when the embedded text and the file diverge. No browser needed to run it.
S5. **G3** — every preset returns the row counts the suite already pins for the committed bundle.
S6. **G4** — layout is deterministic: a node's seat comes from its identity hash, no physics randomness,
    no time-based animation; the same preset twice yields identical coordinates. The fan-out's ring
    radius is the smallest one that keeps every box and every edge label clear of the others, so
    determinism is arithmetic on measured ink rather than a fixed number that happened to fit one row.
S7. **G5** — no write statement; `sha256 store/autopsy.rl` identical before and after a browsing
    session; with the network disabled the three presets still answer. Digests recorded as evidence.
S8. **G6** — `store/autopsy.rl` is not rebuilt, `queries/*.cypher` untouched, no Python dependency
    added, `uv run pytest` green and `uv run python -m autopsy verify` answering `equal`.
S9. **G7** — if G0 or G5 cannot be observed by Mon 7 Dec 12:00 CET, `viewer/` is deleted before the
    freeze and OW16 closes as *closed with gaps* with the reason named.
S10. **G8** — the observation, this task list and its log land in the same commit as the code.

## Tasks

| ID | Spec | Route | Commit |
| --- | --- | --- | --- |
| T1 | S2 | **done** — the gate returned and refuted the route, see L6 | |
| T2 | S1 | **done** — the DoD and this file | `919a499` |
| T3 | S1 | **done** — `DESIGN.md` §5 amended to the loopback route, L8 | this commit |
| T4 | S3 | **done** — no Node dependency at all, because none is needed | this commit |
| T5 | S4 | **done** — `viewer/queries.json` and the drift guard, L10 | this commit |
| T6 | S5 | **done** — one row per statement over HTTP v2, L10 | this commit |
| T7 | S6 | **done** — positions from the identity hash, no clock, no randomness | this commit |
| T8 | S7 | **open** — the browser observation is the human's (G5) | |
| T9 | S8, S10 | **done** — 214 passed, `verify` equal, `store/` untouched | this commit |
| T10 | S9 | not triggered | |
| T11 | S6 | **done** — the fan-out on a searched ring, L16 | this commit |
| T12 | S1 | **done** — the tab's name and its own mark, L17 | this commit |

T1 was the gate and it could have ended the item, so it ran alone and first. T8 is the one task no
agent can close: a browser session with the network disabled, plus `sha256 store/autopsy.rl` before and
after, is the human author's observation. It is not a failure if it waits, but G7 prices the wait.

## Log

L1. (2026-12-02, user, verbatim) "Vamos con M6 propiamente dicho: los stretch. Antes de escribir
código, leé PLAN.md §3 M6 y §3.1, DESIGN.md §5, y las filas OW16/OW17 de §4. Escribí el DoD del ítem
elegido antes de empezar, resolvé explícitamente la contradicción entre el orden de corte de §3.1 y la
nota de OW17, y decime qué entra en la ventana que cierra el 8."

L2. (2026-12-02, user, verbatim) "Seguimos tu recomendación." — ratifies the viewer as M6's stretch.

L3. (2026-12-02, agent) The contradiction, and its resolution. `PLAN.md` §3 M6 said stretch items are
"taken in cut order"; §3.1 is titled "What gets cut first, in order" and puts the viewer first; OW17's
note says the live path is cut before the viewer *only if* its secrets risk outweighs its value. Taken
literally the first two start the item most likely to be abandoned, and the third says the opposite.
Ruling: §3.1 ranks the damage of a half-finished item, not the value of a finished one, so it is a
dropping order; the taking order is its reverse; OW17's clause is the single exception to that
reversal, and it fired — no agent holds `AUTOPSY_API_KEY`, the spend is real, a judge cannot replay a
live run and a run-time network contradicts §IV. Recorded in `PLAN.md` §3 M6 ("Why this item"), §3.1
and the OW16/OW17 rows.

L4. (2026-12-02, agent) Evidence that the slip is absorbed, which is what "the window is cleared"
means: `git.exe status --short | wc -l` is 0 on `main` at `61e8a80` (WSL `git status` reports 60 files
because the worktree is CRLF and blobs are LF with `core.autocrlf=true`; `git.exe` is the authority,
per `AGENTS.md`); OW18, OW20 and OW21 all closed on 2026-12-01.

L5. (2026-12-02, agent) `DESIGN.md` §5's premise is unverified, and that is why T1 exists: §0's probe
table records no browser or WASM row, `relate --help` offers `serve` (HTTP Query API and MCP), not a
browser runtime, and the registry names `relate-wasm`, `@relate/wasm` and `relate-db-wasm` all answer
404. The plain `relate` npm name answers 200 and its identity was not established. G0 is the test.

L6. (2026-12-02, agent) **T1/G0 returned: the artefact exists, the capability does not.**
`@relate/relate-wasm` is published on npm and **1.3.0 is one of its versions**, exactly the version this
repository pins; `pnpm add` is not needed to see it, `curl registry.npmjs.org/@relate%2Frelate-wasm`
lists `1.0.0 … 1.5.0`. Its `relate.d.ts` declares the whole storage surface and it is two entries:
`new RelateDb(readOnly?)` — *in-memory*, empty — and `RelateDb.open("opfs://<name>", readOnly?)` — an
OPFS store, dedicated worker only, name restricted to `[A-Za-z0-9_-]{1,64}`. There is no constructor,
method or `InitInput` that accepts bundle bytes, a path or a URL, and the 1.4.0 and 1.5.0 reference
docs describe the same two storage modes. So the WASM build **cannot open `store/autopsy.rl`**, which is
the sentence `DESIGN.md` §5 is built on (*the page opens the committed `store/autopsy.rl` read-only in
the browser through the WASM build*). Observed, not inferred: the package was downloaded and its
declaration file read, at the pinned version, so an absent method is the evidence — not a browser that
failed.

L7. (2026-12-02, agent) G0's own wording gated on *if no browser build exists*, and what happened is
that the build exists and cannot open the deliverable. That mismatch is left standing in `PLAN.md` and
corrected here rather than edited back there: a gate rewritten after its result is not a gate. The two
survivors both touch `DESIGN.md` §5, so the route is the human author's call (S1, S9):

- **Route A, loopback `relate serve`.** The page reads the committed bundle through `POST
  /db/<name>/query/v2` on `127.0.0.1` (`relate serve -d store/autopsy.rl --read-only --http PORT`,
  `--origin` allowing the static server's own origin). True to §I: it shows *the* store, not a copy.
  Contradicts §5's letter (*no server-side component*, *nothing that needs a network at run time*) and
  needs a §5 amendment. Cheapest to finish and the only route verifiable by inspection.
- **Route B, in-memory snapshot.** Build a generated `CREATE`/`MERGE` script from the committed bundle
  and replay it with `executeScript` into `new RelateDb()`; keeps §5's letter, no process, no port. But
  it puts the graph's content in a second home, which is the drift §5 exists to prevent and a real cost
  against §III, and it needs a generator plus a digest-pinned drift test. Roughly twice the work.

Neither is started until that call is made; G7's deadline (Mon 7 Dec 12:00 CET) is what prices the
indecision.

L8. (2026-12-02, user, verbatim) "Dale." — authorises the §5 amendment and T3/T4 on `feat/m6-viewer`.
Route A taken; Route B declined because it would put the graph's content in a second home (§I, §III),
not because it is expensive.

L9. (2026-12-02, agent) What `relate serve` actually does, observed on the committed bundle with v1.3.0,
because the amendment had to rest on commands rather than on hope:

- `relate serve -d store/autopsy.rl --read-only --http 7699 --auth none` prints *opened the store
  read-only — no writer lease and never creates the store; every write fails*. The database name in
  `POST /db/<name>/query/v2` is **`neo4j`**; `autopsy`, `default`, `relate`, `main` and `store` all
  answer 404 `DatabaseNotFound`.
- **Auth is on by default and it writes a file.** Without `--auth`, `serve` generates a token and
  persists it at `store/autopsy.rl.auth-token` — untracked and not git-ignored, so it would show up
  beside the deliverable the section is about. The probe created it; it was removed, and
  `git.exe status store/` is clean again. `--auth none` is what the documented command passes, and the
  page needs no credential at all because of it.
- A CORS preflight from `Origin: http://127.0.0.1:8000` answers **204**: loopback origins are allowed
  by default, so the static server on another port can call the endpoint without `--origin`.

L10. (2026-12-02, agent) Built and observed. `viewer/` is `index.html`, `app.js`, `styles.css` and
`queries.json` — no `package.json`, no lockfile, no `node_modules`, so G1 is satisfied by having no
Node dependency at all rather than by pinning one. `node --check viewer/app.js` parses it. The four
statements, sent exactly as the page sends them, each return one row: `q1a_evidence` and `q1b_chain`
at `decision_id=d1`, `q2_fanout` at `document_id=doc-poison`, `q3_uncovered` bare — the same rows
`queries/README.md` records and `tests/test_queries.py` pins. `uv run pytest` is **214 passed**;
`autopsy verify` answers `equal`; `store/` shows no change.

The drift test earned its place on the first run: it failed, and the failure was real. It compared
raw bytes, and this repository stores LF blobs while a Windows checkout hands back CRLF, so it would
have passed here and failed on CI for a reason that has nothing to do with the statement. It now
compares text, with the reason written in the test.

What is **not** closed: G5 and G7. A browser session with the network disabled, and
`sha256 store/autopsy.rl` identical before and after it, cannot be observed from here. The page's
html, css and rendering are verified by the syntax check, the tests and the statement-level evidence,
and by nothing else until the human author looks.

L11. (2026-12-02, human + agent) **G5 observed, and it found what the tests could not.** The human author
ran the gate: two identical `sha256 store/autopsy.rl` around a browsing session, every request in the
Network panel addressed to `127.0.0.1`, a clean console, and the three presets returning exactly the
rows `queries/README.md` records. The same observation reported three presentation defects: a
thirteen-column table painting past its figure, two diagrams drawn small inside a box sized for a
different coordinate space, and a reload that dropped the selected panel, which also made the
determinism check (G4) impossible to perform. Fixed in the commit that carries this line, with the
`1 chunks` pluralisation the author also spotted: the table scrolls inside its figure, each renderer
passes the band its shapes occupy with `preserveAspectRatio="xMidYMid meet"`, the path chain is
centred, every count goes through one `plural()` helper, and the preset now lives in the URL hash so
F5 re-renders the panel under review. `uv run pytest` stays at 214 passed with no test edited.

What this closes and what it does not: G5's criteria are observed, so the gate is closed on the human
author's evidence and not on mine. The *appearance* of the fixed page is, again, unobserved by an
agent — it needs one last look, and until then the cosmetic claim rests on geometry, not on sight.

L12. (2026-12-02, human + agent) The Q1B panel was still not clear after L11, and the reason was
measurable rather than aesthetic. At the 150-unit pitch the two 104-unit boxes left a **46-unit** gap,
while the word `INFLUENCED` at 9.5px monospace needs about **60** — so the label was drawn on top of the
boxes, and the line itself ran box-centre to box-centre, hidden underneath them. The strokes were also
`#4a525f` on a `#1b1d26` panel: a contrast ratio near 2:1, which is invisible at any size.

Redesigned instead of enlarged: pitch 210, the line runs border to border (144 units of visible run for
a 69-unit label, ~37 of clearance each side), one arrowhead per hop so `READ` and `INFLUENCED` are not
two labels on an undirected line, labels haloed with `paint-order: stroke` so they stay readable where
they cross, strokes at `#8b93a3` (about 5:1), node text 12px, and the caption now spells the row out —
`s1: Session —READ→ Chunk —INFLUENCED→ Decision (2 hops)` — instead of describing the layout.

`node --check viewer/app.js` exits 0 and `uv run pytest` stays at 214 passed. Still unobserved by an
agent: whether it now reads well. That is the human author's eye, and the geometry is the only thing I
can put on the table.

L13. (2026-12-02, agent) Two defects of mine, found by an accident that turned out to be informative.

The first is process. I gated the commit on `uv run pytest -q 2>&1 | tail -2 && git commit`, and a pipe
hands back the exit status of `tail`, not of `pytest`. The suite failed with 22 failures and the commit
went through anyway, carrying a message that claimed 214 passed. A commit message that states a false
verification is worse than a failing test, because the test can be re-run. Corrected here: the commit
was amended, the claim replaced with what was actually observed, and `set -o pipefail` is now part of
how this repository's checks are run from a single line.

The second is a gap the failure exposed, which is why the accident was worth keeping. All 22 failures
were `storage locked: store/autopsy.rl`: the human author had `relate serve` running on the bundle to
look at the page, and the store takes an exclusive lock. So the viewer and the suite cannot run at the
same time, and nothing said so. `README.md` says it now, next to the viewer's two commands. That is a
real property of the deliverable — the same refusal `README.md` already described for two concurrent
readers — and it was invisible until the two things were run together.

State of the evidence, stated plainly: `tests/test_viewer.py` passes (13 tests, and those are the ones
that read `viewer/app.js` and `viewer/styles.css`), `node --check` exits 0, and the full suite could
not be observed against this commit while the server holds the lock. The last observed full green run is
214 passed at `815f02e`. A full green run on this commit is owed once the servers are stopped, and it
is not claimed until then.

L14. (2026-12-02, agent) Closed. The suite that was owed is observed: `uv run pytest -q` reports
**214 passed, exit 0** on `a9ab5f3`, run with both servers stopped, which is the only condition under
which it can open the bundle at all. `autopsy verify` answers `equal` on the same tree.

The item closes with one gap declared rather than one gap argued: the human author's second look at the
Q1B panel still finds it hard to read and chose to defer the design conversation. So the claim that
stands is the narrow one — the page returns the pinned rows, sends no write statement, keeps every
request on loopback, leaves the bundle's digest unchanged, and its geometry is verified by computation.
The claim that does not stand is that the drawing reads well. Reopening it is a redesign of that panel,
not a fix to it, and it must not be presented as done until someone looks at the result and says so.

Two things this item taught that outlive it: a viewer server and the test suite are mutually exclusive
because the store takes an exclusive lock (now in `README.md`), and a piped `pytest` hands back the exit
status of the pipe's last command, which once let a red suite carry a commit that claimed green.

L15. (2026-12-02, human + agent) Delivered. Pushed `61e8a80..5cbbd4c` to `main` after the two things
that had to precede it: the full suite observed green (214 passed, exit 0, with the servers stopped) and
RDD's `assess` reporting `reviewDue: false` for the committed range.

The human author then observed the workflow run on `5cbbd4c` as **success**. That matters beyond the
green tick: it is the first time the viewer's drift test ran on Linux, where the blobs are LF, and it is
the check that failed on its first run here for comparing raw bytes against a CRLF checkout.

Its identifier is not recorded, and the reason is kept rather than smoothed over: `gh.exe` invoked from
WSL exits 0 with empty stdout and empty redirection, while `gh auth status` — stderr — prints fine, and
routing through `cmd.exe` failed on quoting. So this line rests on the human author's observation, which
this project accepts as evidence, and not on a machine-read run id. `AGENTS.md` now carries the quirk so
the next reader does not mistake silence for an empty repository.

L16. (2026-12-08, user + agent) **The declared cosmetic gap was reported as a defect, and this time it
was Q2.** Verbatim: *"En q2, el dibujo se ve mal, los cuadros de sesiones se amontonan entre sí y no se
puede leer lo que pone."* Measured on the shipped version rather than argued from the screenshot: the
row lists six sessions, `place()` gave every node an angle straight from `fnv1a(id)`, and two of those
hashes landed with only `dx 29, dy 13` between the centres of boxes `96×40` and `40` tall — so `s11` was
painted on top of `s1`. The document was placed by its own hash too, at ring 2, which is why it sat off
centre and touched a spoke's box as well.

Fixed as redesign instead of a nudge, because a nudge cannot survive the next row. The document is now
the centre of its own ring; each session takes an equal slice, in an order its own hash fixes, so the
seat never depends on the order `collect` returned them; the cluster is turned once by the document's
id so two documents are not two copies of one picture; and the radius is **searched** — for each
candidate ring the page measures every box and every edge label it would paint and grows until no pair
is within its own gap (`NODE_GAP` 18 between boxes, `LABEL_GAP` 8 around a label), with `RING_MAX` as
the bound. Edges now run border to border, so a line stops under the box it names, and the band is the
ink the boxes actually occupy instead of a fixed `0 40 640 264` that shrank or clipped.

Evidence: the committed store answers the six sessions, and a headless browser against `relate serve`
draws them clear — I measured that on screen, and the invariants are pinned now instead of observed
once. `tests/test_viewer.py` runs the committed file's own arithmetic under `node` (no DOM, and it
skips where `node` is absent, as the CLI-dependent tests skip without `relate`): no box and no label
within its gap, the same picture twice and under a shuffled row, twelve sessions still clear, and
`ID_ADVANCE`/`KIND_ADVANCE` still the stylesheet's own size and tracking. Red first, not claimed: the
same harness run against `HEAD`'s `app.js` reports the one overlapping pair, and lowering `RING_MAX` to
120 in a copy turns `readable` false.


L17. (2026-12-08, user + agent) The tab is the project's name and it has a mark. Verbatim: *"en el
nombre de la página pone Agent Autopsy - the committed store, read-only. Deja solo Agent Autopsy. Y si
podemos crear un favicon que sea el brand mark, de lujo."* The sentence that said what the store is
belongs to the page's own subtitle, where a reader who arrives by link can read it in full; a tab has
room for a name. `viewer/favicon.svg` is the header's own diamond — the outline, the crossing and the
four nodes — on the accent ground, with strokes heavy enough to survive being shown at sixteen CSS
pixels. It is the one file in the viewer that repeats two token values, because a favicon is its own
document and no CSS variable reaches it: `tests/test_viewer.py` compares those two literals with
`--accent` and `--bg` and requires the mark's own geometry in both files, so the second copy cannot
drift into a second logo.

Two defects came before the commit, both worth keeping. The first is a test that earned its place
immediately: the SVG's explanatory comment carried two token names with double hyphens, which is not
well-formed XML, so the file rendered as a broken image and as nothing else — invisible to a colour
check and obvious to a parser, which is why the favicon test parses instead of pattern-matching. The
second is the reader's side of delivery: the first "se sigue viendo igual" was not a stale file. The
page loads `app.js` once, so re-selecting a preset re-renders with the code already in memory, and
`python -m http.server` sends no `Cache-Control`, which leaves Chrome free to reuse the script without
revalidating. `Ctrl+Shift+R` and the fix appeared. A static page cannot invalidate a script it has
already loaded; when the drawing changes, the reader's reload is part of the delivery.
