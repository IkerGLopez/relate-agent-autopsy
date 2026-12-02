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
S6. **G4** — layout is deterministic: positions from the node's identity hash, no physics randomness,
    no time-based animation; the same preset twice yields identical coordinates.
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
| T1 | S2 | **done** — the gate returned, see L6 | |
| T2 | S1 | done: the DoD and this file, `docs(m6)` | pending commit |
| T3 | S3 | inline | |
| T4 | S4 | inline | |
| T5 | S5 | inline | |
| T6 | S6 | inline | |
| T7 | S7 | inline, needs the human's browser | |
| T8 | S8, S10 | inline | |
| T9 | S9 | only if T1 or T7 fails | |

T1 is the gate: it may end the item, so it runs alone and first. Nothing after it starts before it
returns. T7 cannot be observed by an agent — a browser session with the network disabled is the
human's to run, and it is the one gate that needs a human in the loop; it is not a failure if it waits.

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
