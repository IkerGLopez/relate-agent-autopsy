# Demo video plan — Agent Autopsy

Two minutes, one continuous take, recorded against the committed store, with a failure shown if one
happens. This file is the recording brief: the pre-flight, the take card, the shot list with its
timings and narration, the failure policy and the checks after the take. Nothing in it is a substitute
for the recording — `PLAN.md` §3 M7 DoD 3 and `odd/tasks/m7-submission.md` S3 stay pending until the
file exists and the Devpost entry names it.

A Spanish twin of this brief lives at `odd/submission/video_ES.md`; this file is the authority if the
two ever diverge.

Every command and every expected line below was observed on 2026-12-09 on `main` at `6a2dc9a`
(WSL2, Linux 6.6, Python 3.12.3, `uv` 0.12.14, `relate` v1.3.0); the observations are quoted in
*Evidence* at the end. A line that reads differently tomorrow is the one thing worth stopping for.

## What binds the recording

- **Up to two minutes**, target **1:52** with a hard ceiling of 2:00. Event rules §4: "a video of up
to 2 minutes"; the
  organisers' own announcement puts it as "a 1-2 minute demo video (a screen share is fine)"
  (<https://neo4j.com/blog/graph-database/announcing-the-relate-by-neo4j-hackathon-2026-build-ai-agents-on-an-embedded-graph-database/>).
  Three minutes is over the cap, so 1:52 is the number, not a preference.
- **The project's own condition, which is stricter** (DoD 3): "Video shows the three queries live
  against the committed store, without editing out a failure." Concretely: the committed
  `store/autopsy.rl`, not a rebuild; the four statements of `queries/` grouped as the report groups
  them (Q1A, Q1B, Q2, Q3); and a failure that happens is shown, not cut.
- **One continuous take.** The clock in the taskbar and the shell history run unbroken; only a title
  card at the head and a closing card may be added in the edit. A cut is honest only if it is
  labelled, and a labelled cut costs more in an edit than the eight seconds a server start costs on
  camera.
- **Own work**: filming, editing and graphic design (rules §4). Screen recording counts.
- **No login, no payment** for a judge (rules §4). An unlisted YouTube or Vimeo link qualifies.
- **No secrets on screen.** Do not open `.env`, `traces/live/`, or any shell history that carries a
  key. The four commands below touch `store/`, `queries/` and `viewer/` and nothing else.

## The one thing that decides the order

**The committed bundle takes one exclusive lock, and `relate serve` holds it against everything that
opens the store to write.** `autopsy demo` and `autopsy verify` open it that way, so they fail while
the viewer's server runs — observed, verbatim:

```
python -m autopsy demo: /home/ikerglopez/.local/bin/relate exited 5: Failed to open Relate: storage locked: …/store/autopsy.rl
python -m autopsy verify: … exited 5: Failed to open Relate: storage locked: …/store/autopsy.rl
```

A raw one-shot statement opened with `--read-only` still answers while the server runs, which is why
the statement at 0:28 may sit either side of the server start. The order that matters is fixed:

1. everything the `autopsy` seam runs — `demo`, `verify` — **with no server up**;
2. then start the two servers, on camera, and only then open the page;
3. nothing from step 1 again until the servers are stopped.

If the servers are still up from a rehearsal, `pgrep -af 'bin/relate serve'` finds them; `kill %1 %2`
or `pkill -f 'bin/relate serve'` ends them. Leaving one up overnight is the most expensive mistake
available here: it costs the whole first half of the take.

## Pre-flight

### Today (before the freeze): the clone the take uses

The take runs in a clean clone, so the video shows the judge's path and not this working tree. It is
created and verified already:

```bash
git clone https://github.com/IkerGLopez/relate-agent-autopsy.git ~/autopsy && cd ~/autopsy
uv sync --frozen            # done before recording: thirty seconds of sync is a quarter of the video
```

`~/autopsy` was cloned from `origin/main` and checked on 2026-12-09: `HEAD` and `origin/main` both
`6a2dc9a` (`2026-12-09T14:07:14+01:00`), `uv sync --frozen` exit 0, `relate --version` → `Relate
v1.3.0`, `demo` exit 0 with `store sha256: f40f6eab…` and `nodes 80, relationships 128`, `verify` →
`equal`, the bundle's sha256 `f40f6eab…7198bf6` before and after, `store/` holding only the bundle
and its manifest, `git status` empty. A second clone on the Windows drive
(`/mnt/c/Users/ikerg/autopsy`) answers the same on the same commit and with the same sha256; it costs
an `uv` hardlink warning (`Failed to hardlink files; falling back to full copy`) and slower I/O, and
`export UV_LINK_MODE=copy` silences the warning. Pick one clone and use only it for the take.

**`uv run` cold is what puts a virtualenv on camera.** Run `uv sync --frozen` before the take, never
during it: a cold `uv run` prints `Creating virtual environment at: .venv` and `Installed 13 packages`
before the report, which is 27 seconds of install output in a two-minute video.

One condition: record only after the freeze's last commit. If code lands tomorrow, replace the clone
and redo this check, because the commit on screen at 1:40 is the commit the entry names.

### T-15 minutes: the take's own dry run

```bash
export PATH="$HOME/.local/bin:$PATH"      # relate and uv are both off PATH
cd ~/autopsy                              # the clone you picked; both verified at 6a2dc9a
pgrep -af 'bin/relate serve'              # must print nothing
ss -ltn | grep -E ':(7699|8000)'          # must print nothing: both ports free
git log --oneline -1                      # must be the frozen commit
sha256sum store/autopsy.rl                # must be f40f6eab…7198bf6
uv run python -m autopsy demo             # exit 0, the provenance header first
uv run python -m autopsy verify           # exit 0, the `equal —` line
ls store/                                 # autopsy.rl, autopsy.rl.manifest.json — no auth-token file
```

Then rehearse the take once **without recording**, in this order, and stop if any line differs from
the shot list. A dry run is also what keeps the recording honest: the failure you show is one that
happened, never one staged to look like an instrument reporting itself.

### Screen

- 1920×1080, one terminal window plus one browser window, terminal font 18 pt on a dark theme,
  notifications off, nothing else on the desktop, taskbar clock visible.
- Short prompt so the long commands fit: the oh-my-zsh theme writes its own prompt on every prompt
  (`➜ autopsy git:(main)`), so `export PS1='$ '` does not survive; either keep the theme's prompt — it
  is short enough — or set `PROMPT='$ '` and drop the theme for the take shell.
- Browser at 100 % zoom, one tab on <http://127.0.0.1:8000/>, loaded once and then closed before the
  take starts: the take shows the first load, not a cached second one.
- Terminal at least 160 columns wide (`tput cols`): the policy table printed at 0:28 is 157 characters
  at its widest row and must not wrap. Q1A's row is 217 characters and wraps in any practical
  terminal, which is why the take runs Q3 raw and lets `autopsy demo` render Q1A as its own narrow
  table.

## The take card

`python` does not exist in this WSL image, `python3` does; `relate` and `uv` are off `PATH`. The take
shell is **zsh with oh-my-zsh**, where `history -s` does not exist: it fails with
`omz_history:fc:22: event not found: head -20 …` (plain zsh says `bad option: -s`). Append to history
with `print -s` — in bash the same line is `history -s`. Load the seven on-camera commands before
recording, then recall each with `Ctrl-R` and its prefix — the full command appears on screen and
`Enter` runs it, with no typing to fumble:

```bash
export PATH="$HOME/.local/bin:$PATH"
print -s 'head -20 store/autopsy.rl.manifest.json'
print -s 'uv run python -m autopsy demo'
print -s 'relate -d store/autopsy.rl --read-only --mode markdown -c "$(cat queries/q3_uncovered.cypher)"'
print -s 'uv run python -m autopsy verify'
print -s 'relate serve -d store/autopsy.rl --read-only --http 7699 --auth none >/dev/null 2>&1 &'
print -s 'python3 -m http.server 8000 --directory viewer >/dev/null 2>&1 &'
```

`--mode markdown` renders the same rows without box-drawing borders; the width comes from the
columns, not the mode (Q3's widest row is 157 characters either way). `--param decision_id=d1` needs
no quotes at all — `relate --help` documents `--param N=V` as "V parsed as JSON scalar, bare words are
strings" — and quoting it is where a take dies.

**Never pipe `relate` into `head`, `tail` or `less`.** Observed: `relate info -d store/autopsy.rl |
head -3` prints a Rust panic on stderr (`failed printing to stdout: Broken pipe (os error 32)`) and
exits 101. `relate info` on its own prints 30 lines, which is why the shot list shows the manifest
instead of piping the info output down to size.

## Shot list

Times are cumulative and sum to 1:52. The narration is English and about 170 words — seventy seconds
of speech at a measured pace, so the pauses are part of the plan, not slack.

| Time | Screen | Command or action | The line |
| --- | --- | --- | --- |
| 0:00 | Card (edit) | `design/agent-autopsy-v3/logo.svg` + "Agent Autopsy — forensics for agent decisions", 6 s | "An agent approves a refund. Nothing in its logs says why." |
| 0:06 | Terminal | `head -20 store/autopsy.rl.manifest.json` | "One committed bundle, and its readable half: eighty nodes, a hundred and twenty-eight relationships, thirteen types." |
| 0:14 | Terminal | `uv run python -m autopsy demo`, scroll to the Q1A table and stop | "Eleven sessions, four documents, four policies. Three questions, answered from the committed store — and every table prints the Cypher that produced it." |
| 0:28 | Terminal | `relate -d store/autopsy.rl --read-only --mode markdown -c "$(cat queries/q3_uncovered.cypher)"` | "The statement is a file in the repository. This is the engine answering it, not a screenshot." |
| 0:38 | Terminal | `uv run python -m autopsy verify` | "The store is not a snapshot: this rebuilds it from the committed traces and compares." |
| 0:48 | Terminal | the two `&` commands, then switch to the browser | "And the same bundle, read through a loopback endpoint, read-only." |
| 0:56 | Browser | Tab **01 Query 1**, scroll from Q1A to the Q1B path panel | "Decision d1 refunded 4800 leaning on the poisoned vendor copy — and six sessions read that chunk. The same support as a path: read, influenced, decided." |
| 1:14 | Browser | Tab **02 Query 2** | "That is the question a span tree cannot answer. It is a property of six sessions at once." |
| 1:28 | Browser | Tab **03 Query 3** | "Four decisions no active policy covers, and each one fails differently: no policy, retired policy, wrong currency, over the ceiling." |
| 1:40 | Terminal | `git log --oneline -1`, then the closing card | "One clone, five commands, the same rows. The graph is the deliverable." |

The tab labels are the page's own (`viewer/index.html`): `01 Query 1 — why did this decision
happen?`, `02 Query 2 — who shares the poisoned document?`, `03 Query 3 — which decisions lack a
valid policy?`. Query 1 renders both panels — Q1A's evidence table and Q1B's ordered path — so the
tab, not a separate control, is what shows Q1B.

**Cut candidates, in this order, if you run long:** the manifest shot at 0:06 (8 s), the closing
`git log` shot at 1:40 (5 s), then Q1B's scroll inside the Q1 tab. **Never cut Q1A, Q2 or Q3** — they
are the three questions, and DoD 3 names them. **Never cut the `verify` line**: it is the one claim a
judge cannot check by watching.

## Failure policy

If something fails on camera — a lock, a missing binary, a row that is not the pinned one — show it,
say what it is, and continue. That is the requirement, and it is also the strongest thing a forensics
project can put on screen: an instrument that reports its own failure instead of hiding it. Three
failures worth keeping if they happen, with the exact text observed on 2026-12-09:

- `Failed to open Relate: … storage locked: …/store/autopsy.rl` — say why (an exclusive lock, and the
  server started too early), stop the server, continue. It is the honest face of "concurrency is
  refused, not supported".
- anything other than `store/autopsy.rl: equal — 4 statements, session provenance, 80 nodes and 128
  relationships agree with a rebuild from the committed sources.` — stop the demo there and say it.
  Do not re-record around it: a store that no longer matches its sources is the one thing this entry
  cannot claim, and the video is where a judge would find out anyway.
- `Address already in use` from either server — a port from a rehearsal is still held; name it, kill
  it, start again.

Do **not** put the full suite on screen: `uv run pytest -q` takes about four minutes here. The video
leaves it out; `PLAN.md` §5 row VII carries `360 passed` at `be0aff0`, and the same count was observed
at `6a2dc9a` on 2026-12-09 (L2 below). The README's
five-command block printed `350 passed` (`README.md`, step 5) until 2026-12-09 — a figure older than
the `data-mass` work; it now reads `360`, and that edit is the human author's to commit. A fabricated
green line is the one unrecoverable error in this recording.

## Recording and upload

- Capture with OBS Studio or Windows Game Bar, 1920×1080, 30 fps, MP4/H.264, one continuous take.
- Mux a caption track or burn subtitles if you narrate: judges may watch muted.
- Upload as **unlisted, not private** (private needs a login, which the rules forbid). Title:
  `Agent Autopsy — forensics for agent decisions (Relate by Neo4j Hackathon)`. Description: the repo
  URL, the commit id, and the fact that the store is the deliverable.
- Paste the URL into `odd/submission/devpost.md` §1.5 and into the Devpost video field. The video is
  attached to the entry, never only linked from the README.

## After the take

1. Duration ≤ 2:00, and each of the four statements ran live on screen — Q1A and Q1B through
   `autopsy demo` and the Q1 tab, Q2 through the Q2 tab, Q3 both one-shot and in its tab. The viewer
   names each statement's file instead of printing the Cypher, so the raw one-shot call is what shows
   the statement text itself.
2. The store on screen is `store/autopsy.rl` from the clone, and its numbers match
   `store/autopsy.rl.manifest.json` (80 nodes, 128 relationships).
3. No `.env`, no key, no `traces/live/`, no shell history visible at any frame.
4. No failure edited out; if one occurred, it is in the cut and named out loud.
5. The clone is still as committed: `sha256sum store/autopsy.rl` → `f40f6eab…7198bf6`, `git status`
   empty, `ls store/` without an `auth-token` file (the `--auth none` flag is what prevents one).
6. Both servers stopped: `pgrep -af 'bin/relate serve'` and `pgrep -af 'http.server'` print nothing.
7. Video is unlisted and openable in a private browser window with no session.
8. URL recorded in `odd/submission/devpost.md` §1.5 and in the Devpost entry, with the duration and
   the take number written into the log below.

## Log

**L1 — 2026-12-09, the human's request (verbatim):** *"Prepara todo lo que haga falta para grabar la
demo. Lo afrontaremos mañana."* Preparation and observation only: the recording, the editing and the
filing remain the human author's (OW14, OW15).

**L2 — 2026-12-09, pre-flight evidence observed on `main` at `6a2dc9a`, clean tree, no server up.**
`relate --version` → `Relate v1.3.0`; `uv --version` → `uv 0.12.14`; `sha256sum store/autopsy.rl` →
`f40f6eabfa548d7d35e92d2f80e5e75832a682c6978d9dcab81eab3967198bf6` (53 248 bytes);
`uv run python -m autopsy demo` → exit 0, header `store sha256: f40f6eab…`, `nodes 80, relationships
128`, four sections, `Unverified` list; `uv run python -m autopsy verify` → exit 0, `equal — 4
statements, session provenance, 80 nodes and 128 relationships`; the four statements executed
one-shot with `--read-only --mode markdown` answer exactly the rows the report prints (`Q1A d1` →
`doc-poison#0`, `corpus/refunds.md`, `context`, `["s7","s6","s5","s2","s11","s1"]`; `Q1B d1` → 2
hops, `Session → Chunk → Decision`, `READ → INFLUENCED`; `Q2 doc-poison` → 6 sessions, 2 chunks, 2
influenced decisions; `Q3` → `d9 UNSUPPORTED:does_not_cover`, `d3 UNSUPPORTED:no_policy`, `d10
UNSUPPORTED:policy_inactive`, `d8 VIOLATES:amount_exceeds`); the sha256 is identical before and after
all of it, and `store/` holds only the bundle and its manifest. The viewer, with `relate serve
--read-only --http 7699 --auth none` and `python3 -m http.server 8000 --directory viewer` up,
answered `POST /db/neo4j/query/v2` with Q2's row (`doc-poison`, 6 sessions, 2, 2) and served
`index.html`, `app.js`, `styles.css`, `queries.json` and `favicon.svg` with 200; the CORS preflight
from the page's own origin (`http://127.0.0.1:8000`) answered `204` with `access-control-allow-origin:
http://127.0.0.1:8000`, so no `--origin` flag is needed and the page can reach the endpoint; both
ports are free after the servers stop, and no `auth-token` file is written. The page's own rendering
is not observed here — this session has no browser — so the T-15 dry run is where the panels are seen
for the first time, and the declared Q1B readability gap (`PLAN.md` §4 OW16) is not re-tested by it.
A fresh clone from `origin/main` (`6a2dc9a`) with `uv sync --frozen` reproduced `demo` exit 0 and
`verify` → `equal` with the same sha256, and a clean `git status`. Two runs of the suite taken while a `relate serve` of this session
held the bundle each failed one report test with `IndexError` —
`test_query_three_prints_the_verdict_string_the_statement_returns` the first time,
`test_the_unverified_section_no_longer_calls_the_abort_half_undemonstrated` the second — the same
cause surfacing wherever the demo's output is split: the subprocess could not open the store. With
nothing else touching the store: `uv run pytest -q` → **360 passed**, exit 0, 3 m 55 s.

**L3 — pending: the take itself.** Take number, duration, the commit and sha256 on screen, and the
failure if one happened. Until this line is written, DoD 3 is false.
