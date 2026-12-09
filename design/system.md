---
design_system: v3
project: Agent Autopsy
synced: 2026-12-03
sources: viewer/styles.css
status: v3 is implemented in the viewer — viewer/styles.css, viewer/index.html and viewer/app.js — synced 2026-12-03
supersedes: v2
---

# Design system — Agent Autopsy

`design/agent-autopsy-v3/` is the archived handoff proposal that v3 was migrated from: its
`system-v3.md`, `system-v3.html`, `tokens-v3.css` and `logo.svg` are the input, not the contract.
**This file is canonical**, and `viewer/styles.css` holds every value this file quotes.

The page has one job, and every rule below serves it:

> **The page is an evidence surface, not a dashboard.** Every pixel must be traceable to a
> statement in `queries/` or a field of `relate info`. Nothing is decorative, and nothing
> asserts a fact the store cannot answer.

Audience: a hackathon jury looking at the page for about three minutes, often on a projector,
reading in the author's second language. That audience is why the surface is light, the type is
large, and the layout never asks a reader to hunt.

**History.** `v1` was a dark editorial theme: 113 lines of stylesheet with six colour literals in
selectors, no `@font-face`, and a graph whose edges rendered in the browser's default black. `v2`
replaced the direction on 2026-12-03 with a light, serif-led editorial system and was **never
implemented** — this file described v2 while `viewer/styles.css` still shipped v1 tokens, which is
the drift v3 closed. `v3`, Digital Forensic Editorial, is what the viewer implements today:
mineral ground, sage surfaces, petrol accent, a self-hosted serif and monospace, and a numbered
investigation. Sections 1 to 7 below are read off the shipped files, not proposed.

---

## 1. Palette

Light mineral ground, sage surfaces, petrol accent. Values were chosen against the measured
ratios in section 7, not by eye.

| Token | Value | Usage |
| --- | --- | --- |
| `--bg` | `#f7f9f5` | the page ground — mineral white, never pure white, to cut projector glare |
| `--surface` | `#eaf0ea` | figures, quiet blocks, inline code, the footer bar |
| `--surface-active` | `#dce8df` | the active tab, a graph node's fill, a hovered table row |
| `--line` | `#cdd8ce` | panels and separators: a figure's edge, a table row, the footer's top rule |
| `--control-line` | `#77877d` | the boundary of a control: a tab, the parameter dropdown, `Run` |
| `--ink` | `#172c27` | primary text and data values |
| `--dim` | `#505b55` | secondary text: labels, captions, null cells, edges, provenance |
| `--accent` | `#28594e` | the active state, a node's stroke, the row count, one emphasis per screen |

`--accent` is a deep petrol green. On a light ground it carries the authority a mid-blue loses,
and it measures 7.54:1 on `--bg`, which lets it act as both a mark and a text colour without a
second token.

**Two line tokens, two jobs.** `--control-line` draws the edge of something a reader can operate:
the three tabs, the parameter dropdown, `Run`. `--line` draws everything that is not a control: figure
edges, table row separators, the footer's rule. The split exists because a control's edge is the
only thing that says *this is a control*, so it must clear 3:1 against the ground (section 7),
while a separator carries no such duty — lifting `--line` to 3:1 would draw a grid over the page.
v2 gave its tabs a `--line` border at 1.37:1, which on a projector reads as no border at all.

**One place for a value.** `viewer/styles.css` declares every colour, size, space, radius and
duration once, in its `:root` block; every rule after it reaches a value through `var(--token)`
and never through a literal. A literal in a selector is how v1 drifted: six hexes sat in selectors,
so one theme change meant finding them all. A structural test enforces the rule now —
`tests/test_viewer.py::test_every_colour_in_the_stylesheet_is_a_token` fails on any `#rrggbb`
written outside the block, and `tests/test_viewer.py::test_the_stylesheet_uses_tokens_it_declares_and_no_orphan_alias`
fails on a token that is consumed but not declared, or on the retired `--panel` alias. This
document quotes the values so a reader does not have to open the stylesheet; the stylesheet is
still the only place a value is written down for the page.

### Negative and outcome states

| Token | Value | Usage |
| --- | --- | --- |
| `--bad` | `#a3231f` | the failure colour. **Budget: two active uses, no more** |
| `--bad-bg` | `#f9e5e3` | the fill behind `--bad` |
| `--warn` | `#8a5300` | `UNSUPPORTED` verdicts and non-fatal advisory notes |
| `--warn-bg` | `#f7eed7` | the fill behind `--warn` |
| `--ok` | `#1f6f4a` | `covered` — reserved; no current statement returns it |
| `--ok-bg` | `#e5f0e9` | the fill behind `--ok` |
| `--focus` | `#28594e` | the focus ring, and only the focus ring |

**The `--bad` budget is exactly two:** the `VIOLATES` verdict, and a failed request. Adding a
third means removing one. A colour that marks everything marks nothing, and a jury cannot learn a
signal that appears in five places on the first screen. A failed request is *one* state rendered in
the two places it natively appears — the banner's leading word and the footer's status word — and
`viewer/app.js` sets both from the same branch, so the two never appear apart.

`--warn` and `--bad` are not interchangeable. `UNSUPPORTED` means *nothing authorized this*;
`VIOLATES` means *something authorized it and the effect exceeded it*. Those are two different
findings (`DESIGN.md` §2.4), so they get two different colours.

`--focus` repeats `--accent`'s value under its own name. The two are declared separately because
they are two decisions — a mark and a keyboard affordance — and the day one of them moves, the
other must not move with it silently.

### There is no categorical palette

The obvious thing to add here is a set of hues for series — one per model, one per session.
**This store has no such dimension.** `Session.model` holds `replay:fixture-1` for every session;
nothing records GPT, Sonnet, or any product line. Colouring four model families would encode a
fact the page cannot source, which is prohibition N3.

What the store *does* have is three closed enums, and those are what colour may encode:

| Dimension | Values | Encoding |
| --- | --- | --- |
| verdict (`Q3`) | `UNSUPPORTED:*`, `VIOLATES:amount_exceeds`, `covered` | `--warn`, `--bad`, `--ok` |
| session | `s1`, `s2`, `s3` | **no hue.** The identifier in monospace, `--ink` |

**Witness is deliberately not painted.** The schema's `INFLUENCED.witness` column is a closed enum,
but the shipped `Q1A` table already prints its word in the evidence row, and one hue per enum value
would have to appear in thirteen columns to be learnable. The page spends its one emphasis on the
verdict instead; a future change that paints witness owns that decision and this line.

Sessions are identifiers, not categories. Three arbitrary hues would imply a grouping the store
never asserts, and the same chunk read by `s1` and `s2` is the very thing `Q2` exists to show —
it does not need to be painted.

If a real categorical dimension ever enters the schema, the rule is: **one hue per closed enum
value, never per row**, and every hue carries its word.

---

## 2. Typography

Three families, each with one job, each with a fallback chain that costs nothing:

| Token | Stack |
| --- | --- |
| `--serif` | `"Source Serif 4", ui-serif, Georgia, "Iowan Old Style", "Times New Roman", serif` |
| `--sans` | `"Source Sans 3", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` |
| `--mono` | `"IBM Plex Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace` |

The split is semantic: **a heading is a claim** (serif), **prose and controls are the interface**
(sans), **anything the store produced is data** (mono). A chunk id, an amount, a verdict token,
a Cypher fragment and a file path are all monospace. A sentence written for the reader never is.

**Two families are self-hosted; the sans is not.** Decided 2026-12-03: the serif and the mono
carry the identity, the sans is close enough to its fallback to be worth zero bytes.

| File | Bytes | sha256 (first 16) | Licence |
| --- | --- | --- | --- |
| `viewer/fonts/source-serif-4-600.woff2` | 51,868 | `f018e93afd78ea51` | `viewer/fonts/LICENSE-source-serif-4.md` (SIL OFL 1.1, Adobe) |
| `viewer/fonts/ibm-plex-mono-400.woff2` | 14,648 | `7ced53420784c93c` | `viewer/fonts/LICENSE-ibm-plex.txt` (SIL OFL 1.1, IBM) |

66,516 bytes total, latin subset only, fetched once from the Google Fonts static host on
2026-12-03 (`sourceserif4/v15`, `ibmplexmono/v23`). No network call happens at render time, so this
keeps prohibition N18 (no external URL) intact and needs no package manager to install.

Only weight 400 of the mono exists, so **no mono rule may ask for 500 or 700**: the browser would
synthesize a face that is not in the file, and the synthetic one is what a reader would see. No
mono rule in `viewer/styles.css` asks for anything but 400. Hierarchy in monospace comes from size
and from `--ink` versus `--dim`, which is why the graph node's type slot is smaller and dimmer
rather than bolder.

The two `@font-face` rules, as shipped (paths relative to `viewer/styles.css`):

```css
@font-face { font-family: "Source Serif 4"; font-style: normal; font-weight: 600;
             font-display: swap; src: url("fonts/source-serif-4-600.woff2") format("woff2"); }
@font-face { font-family: "IBM Plex Mono"; font-style: normal; font-weight: 400;
             font-display: swap; src: url("fonts/ibm-plex-mono-400.woff2") format("woff2"); }
```

`design/system.html` points at the same two files as `../viewer/fonts/`, and its page is still
correct if it is opened where that directory is not served: the stacks fall through to Georgia and
Consolas and nothing breaks.

### Scale (base 16 px)

| Token | Value | Family | Usage |
| --- | --- | --- | --- |
| `--fs-display` | `2.5rem` / 40px | serif 600 | the masthead tagline, once per page |
| `--fs-title` | `1.625rem` / 26px | serif 600 | a query step's heading |
| `--fs-lede` | `1.375rem` / 22px | serif 600 | the masthead's provenance sentence, once per page |
| `--fs-body` | `1.0625rem` / 17px | sans 400 | prose in a dense view |
| `--fs-dense` | `1rem` / 16px | mono 400 / sans | table cells (mono), buttons and inputs (sans) |
| `--fs-label` | `0.875rem` / 14px | sans 600 / mono 400 | field labels, step sources, captions, footer, verdict chips, tab numbers |

Line height: `1.15` display, `1.25` title, `1.5` lede, `1.55` body, `1.4` dense, `1.35` label.

The two registers are deliberate: **the claim reads at 22 px**, **a dense surface reads at 16–17 px**.
A table with thirteen columns cannot carry 22 px cells, and a masthead should not be set at 16 px.
Choosing per surface is the rule; picking one number for everything is the mistake.

**`--fs-lede` is spent once.** It appears in exactly one rule — the masthead's `.sub` sentence,
which states what the page is and that it writes nothing. Spending it on a second paragraph would
flatten the display line above it and turn a claim back into body copy.

### The drawing has its own coordinate system

The SVG is drawn in its own units and scaled to the figure's width, so a `font-size` inside it is a
drawing dimension and not a page one. `viewer/styles.css` sets the identifier at **14px** and the
entity type at **10px** with `.06em` of tracking, and `viewer/app.js` measures a node box from
those two sizes: `ID_ADVANCE = 8.4` units per identifier character (0.6 em of 14 px) and
`KIND_ADVANCE = 6.6` units per type character. Change either size in the stylesheet and the two
constants follow, or a label overflows the box measured for it. Nothing measures the rendered
text, because a face that loads late would move the geometry and two reloads of the same query
would no longer be identical.

---

## 3. Layout

| Token | Value | Usage |
| --- | --- | --- |
| `--sp-1` | `4px` | between a label and its control, above the row count |
| `--sp-2` | `8px` | between adjacent tabs, inside a verdict chip |
| `--sp-3` | `12px` | table cell padding, figure caption offset, a tab's inset |
| `--sp-4` | `16px` | inset of an alert, the inline inset of a table cell |
| `--sp-5` | `24px` | **the outer page margin**, and the block rhythm |
| `--sp-6` | `32px` | between a heading and its content, under the masthead |
| `--sp-7` | `48px` | the masthead's top padding, the page's bottom padding |
| `--sp-8` | `64px` | reserved; no current rule spends it |

Page: `--sp-5` (24 px) side margin at every width, content centred on a `72rem` measure, single
column unless a pattern below says otherwise. `main` and the header share the measure, so the
headline, the tabs, the figures and the tables all start on the same left edge. Nothing scrolls
horizontally at the page level; a wide element owns its scroll inside its own wrapper.

### The five patterns

Every screen picks one. They alternate on purpose, so three screens do not arrive as three
tables.

| Pattern | Shape | Screen it fits |
| --- | --- | --- |
| **P1 — canvas and one sentence** | full-width figure, one headline above it, one sentence below | the store as a graph: 80 nodes, and the one thing it proves |
| **P2 — clean table** | one table, no chrome, headers at `--fs-label` | `Q3`: which decisions have no valid policy |
| **P3 — asymmetric grid** | 1/3 text or filters, 2/3 evidence | `Q1A`: the cited chunk on the left, the decision and its path on the right |
| **P4 — figure and context line** | one number at `--fs-display`, one line under it naming its source | `6 of 11 sessions`, `4 of 6 decisions`, `80 nodes · 128 relationships` |
| **P5 — short text block** | prose only, no image, no panel | provenance, and the four `## Unverified` lines |

**P4 has one hard condition:** the number must be a count a statement returned, and the context
line must name the statement. `6 of 11 sessions` passes. `Graph health: 94%` is prohibition N3.

---

## 4. Radius, elevation, motion

| Token | Value | Usage |
| --- | --- | --- |
| `--r-sm` | `2px` | tabs, the parameter dropdown, `Run`, verdict chips, inline code, an alert's command block |
| `--r-md` | `4px` | figures, alerts, and a graph node's `rx` |
| `--r-full` | `999px` | reserved and unused — see below |
| `--dur` | `120ms` | hover, focus, active — the only transitions that exist |
| `--ease` | `cubic-bezier(0.2, 0.6, 0.2, 1)` | with `--dur`, nothing else |

**`--r-full` stays declared and unused.** It costs one line and gives a future round element a
name instead of a literal, but nothing on the page is round: a verdict chip is rectangular on
purpose (S6), and a pill reads as a tag rather than as a finding. The token block is the one place
a value may wait for a consumer; a selector is not.

**Elevation: none.** No shadow, no blur, no glow, nowhere. On a light ground a panel is separated
by `--surface` and a one-pixel `--line`; a shadow is prohibition N21.

**Motion: one transition class, and an off switch.** Tabs and `Run` transition their background and
colour; nothing else moves, no geometry animates, no number counts up. `@media (prefers-reduced-motion: reduce)`
sets `transition: none` and `animation: none` on everything, so a reader who asked for no motion
gets none rather than a faster version (N10). The page is also identical on every load without it:
node positions come from a hash of the node's identity, not from an animation settling.

---

## 5. Components

| Component | Rule |
| --- | --- |
| **Preset tab** | `--surface` fill, 1 px **`--control-line`** border, `--r-sm`, `--fs-dense` sans, text left-aligned, the whole surface the hit target. Two slots: the number `01/02/03` in `--fs-label` mono `--dim`, then the question the catalogue asks. Active: `--surface-active` fill, `--accent` text, the question at weight 600, and `aria-current="true"` on the button, so selection is never hue alone (N7). Hover paints `--surface-active`. The frame is the control line, never a state colour (N20). |
| **Section heading** | `--fs-title` serif 600 in `--ink`, `--sp-6` above and `--sp-3` below. **Nothing is drawn under it** — no rule, no accent bar, no `hr` (N19). The gap is the separation. |
| **Table** | Cells mono at `--fs-dense` with `tabular-nums`, because every cell here is a value the store produced. Headers sans 600 at `--fs-label` in `--dim`, uppercase, `.06em` tracking. Padding `--sp-3 --sp-4`, row separator `--line`, hovered row `--surface-active`. Wrapped in `.table-wrap` with `overflow-x: auto`, so thirteen columns scroll in their own box and the page itself never scrolls sideways (N14). A null cell keeps the word `null` in `--dim` italic — never an em dash, never blank. |
| **Figure and graph** | `--surface` fill, `--line` border, `--r-md`, `--sp-5` inset; `figcaption` mono at `--fs-label` in `--dim`, and the `figcaption` is the drawing's only description — the SVG is `aria-hidden`, so the sentence is announced once rather than twice. Nodes are **40 units tall** in the drawing's own coordinates, `--surface-active` fill, `--accent` 1.4 stroke, `rx` from `--r-md`. Two text slots — `svg .node .node-kind` for the entity type at 10 px uppercase `--dim`, `svg .node .node-id` for the identifier at 14 px `--ink`. A row that carries no identifier draws one centred label rather than inventing a second line. The drawing scales to the figure's width, so `figure svg` carries a 34 rem floor and `.figure-canvas` owns the horizontal scroll below it: at 375 the alternative is a 14 px identifier painted at about 6 px. Edges `--dim` at 1.5, labels 14 px `--ink` with a 5 px `--surface` halo so a label crossing its own line stays readable. `Q1B` puts **one arrowhead per hop**, because direction is part of the answer; `Q2` draws **none**, because an aggregate asserts no order. |
| **Verdict chip** | Rectangular: `--r-sm`, `-bg` fill with the matching text colour, mono `--fs-label`. The chip carries the exact token the statement returned, colon included — `UNSUPPORTED:no_policy` — because the word is the evidence and the frame only adds emphasis (N8). `VIOLATES:*` takes `--bad`, `UNSUPPORTED:*` takes `--warn`, `covered` takes `--ok` and stays reserved until a row returns it. |
| **Alert** | Neutral `--line` frame over `--warn-bg`, or over `--bad-bg` when the state is a failure; `--r-md`, `--sp-4` inset. The first line is one word — `Failure` or `Notice` — uppercase `--fs-label` in `--bad` or `--warn`; the body follows in `--ink`. A message that is a command is set in a `--bg` block with `--r-sm`, its own line breaks preserved, because a re-wrapped command cannot be copied. The frame never takes the state colour (N20). |
| **Field** | Label above its control, sans 600 at `--fs-label` in `--dim`. The control: `--bg` fill, 1 px `--control-line` border, `--r-sm`, mono value at `--fs-dense`. Its edge is the only thing that says a reader can operate it, so it takes the 3:1 token. A control the store leaves no value for is inert, and takes `--line` instead — the token that means *not a control* — with `Run` going inert beside it rather than offering an action it cannot perform. `Run` is a `--surface` control with the same border, `--r-sm`, and a 600 label. |
| **Footer** | `position: sticky`, **not `fixed`**, plus `margin-top: auto` in a flex column. A sticky bar keeps its own space at the end of the document, so a footer that wraps to three lines at 375 px cannot hide the last row of the last figure — the failure `fixed` causes and the reason this is not `fixed`. Full width, `--surface` fill, `--line` top rule, mono at `--fs-label` in `--dim`, with `--bad` spent only on the `failed` status. Its inline padding is `max(--sp-5, (100% - 72rem)/2 + --sp-5)`, which centres the text on the same 72rem measure as the page. |
| **Focus** | 2 px `--focus` ring at 2 px offset on every button, input and select, at 7.54:1 against the ground. Never `outline: none` without a replacement. |

**One step, one contract.** A step is drawn in the order the request happened. The heading names
the step; the line under it names the statement file (`queries/q1a_evidence.cypher`) and is
appended **before** the request goes out; the row count (`2 rows`) is appended **only after** a
response returned it. A number on this page exists once the store has produced it (N3), so a
failed request cannot leave a count behind that describes nothing.

---

## 6. Prohibitions

Twenty-two rules. The first half protects the evidence; the second half protects the surface.
Each one names the failure it prevents.

**Content**

1. **Data the store did not produce.** No illustrative rows, no sample numbers, no placeholder
   geometry baked into the page as design. This is the trap that refuted the WASM premise
   (`DESIGN.md:875-904`): a page holding its own copy of the content is a second home for it.
2. **Lorem ipsum, invented names, invented counts.** Every visible string is either the store's
   or the page's own labels.
3. **A metric no statement answers.** `80 nodes` is evidence because `relate info` reports it.
   `Graph health: 94%`, `confidence: high`, a completeness ring: forbidden.
4. **More certainty than the report.** `src/autopsy/report.py:58-66` fixes four lines of what is
   *not* verified. No screen may look more certain than that list.

**Mark**

5. **Decorative charts.** No pie, donut, gauge, sparkline, area fill, or bar whose length is not
   a number in a result row.
6. **A legend that explains the layout.** The caption names the row it draws; it never explains
   the picture.
7. **Color as the only carrier of meaning.** Every verdict, witness, and state carries its word.
8. **A bare colored dot** or a status light with no label.

**Motion**

9. **Motion that moves data.** No physics, no force-directed settling, no counting numbers, no
   draw-on-load. Positions come from a hash (`viewer/app.js:158-162`); a reload is bit-identical
   and that determinism is a test.
10. **Any transition without a `prefers-reduced-motion` counterpart.**

**Delivery**

11. **A write path, a credential, or traffic beyond loopback.** Read-only, `--auth none`,
    `127.0.0.1`. No exceptions for the demo.
12. **A framework or a build step.** No React, no Tailwind runtime, no bundler, no
    `node_modules`, no JSX. `AGENTS.md` and `DESIGN.md:862-864` make this a design constraint: a
    generator that returns a component has returned something this project cannot ship.
13. **A second source of truth for the Cypher.** The statements are copied verbatim from
    `queries/` and compared by a test (`tests/test_viewer.py:31`).
14. **Hidden scroll.** No horizontal scroll on the page, no clipped cell, no overflow the reader
    cannot reach.
15. **An icon library or an icon font.** If an icon is needed, it is inline SVG drawn for that
    purpose.

**Surface**

16. **Dark themes.** The ground is `--bg`, light, on every screen.
17. **Emojis, anywhere**, including in data and in captions.
18. **Any external URL.** No CDN, no web font from a server, no remote image, no analytics
    beacon. A test now enforces it: `tests/test_viewer.py::test_the_page_reads_nothing_beyond_loopback`
    walks `app.js`, `index.html` and `styles.css` and rejects every absolute URL that does not
    start with `http://127.0.0.1:` (the served endpoint) or `http://www.w3.org/` (the SVG
    namespace, an identifier rather than a request).
19. **Underlines or decorative rules under a title.** No `border-bottom` on a heading, no accent
    bar, no `hr` used as ornament. Vertical space separates; nothing draws a line to say so.
20. **Cards with a colored border.** A panel's border is `--line`, always. State colour lives in
    the fill and in the word, never in the frame.
21. **Drop shadows, gradients, blur, glow, textures, parallax.** None of them are elevation
    here; a panel is separated by surface and rule.
22. **Icons enclosed in circles**, badges, and any round frame drawn only to contain a glyph.

---

## 7. Contrast, measured

Computed with the WCAG 2.1 relative-luminance formula from the values in `viewer/styles.css`, not
asserted:

| Foreground | Background | Ratio | Required |
| --- | --- | --- | --- |
| `#172c27` ink | `#f7f9f5` bg | 13.90:1 | 4.5 |
| `#172c27` ink | `#eaf0ea` surface | 12.73:1 | 4.5 |
| `#172c27` ink | `#dce8df` surface-active | 11.68:1 | 4.5 |
| `#505b55` dim | `#f7f9f5` bg | 6.68:1 | 4.5 |
| `#505b55` dim | `#eaf0ea` surface | 6.11:1 | 4.5 |
| `#505b55` dim | `#dce8df` surface-active | 5.61:1 | 4.5 |
| `#28594e` accent | `#f7f9f5` bg | 7.54:1 | 4.5 |
| `#28594e` accent | `#eaf0ea` surface | 6.90:1 | 4.5 |
| `#28594e` accent | `#dce8df` surface-active | 6.33:1 | 4.5 |
| `#172c27` ink | `#f7eed7` warn-bg | 12.74:1 | 4.5 |
| `#172c27` ink | `#f9e5e3` bad-bg | 12.16:1 | 4.5 |
| `#a3231f` bad | `#f9e5e3` bad-bg | 6.16:1 | 4.5 |
| `#8a5300` warn | `#f7eed7` warn-bg | 5.48:1 | 4.5 |
| `#1f6f4a` ok | `#e5f0e9` ok-bg | 5.24:1 | 4.5 |
| `#28594e` focus | `#f7f9f5` bg | 7.54:1 | 3.0 |
| `#cdd8ce` line | `#f7f9f5` bg | 1.39:1 | 1.0 (non-text separation) |
| `#cdd8ce` line | `#eaf0ea` surface | 1.27:1 | 1.0 (non-text separation) |
| `#77877d` control-line | `#f7f9f5` bg | 3.57:1 | 3.0 (control boundary) |
| `#77877d` control-line | `#eaf0ea` surface | 3.27:1 | 3.0 (control boundary) |
| `#77877d` control-line | `#dce8df` surface-active | 3.00:1 | 3.0 (control boundary) |

Every text pair clears AA with margin; the lowest is 5.24:1 (`--ok` on `--ok-bg`), and the alert's
body — `--ink` on `--warn-bg` or `--bad-bg` — sits above 12:1 either way. The focus ring clears
the 3:1 non-text bar at 7.54:1.

The one pair that needs the argument is **`--control-line` against `--bg` at 3.57:1**. A control's
boundary is non-text content under WCAG 1.4.11, so 3:1 is the bar, and this is the token that has
to clear it: `--line` at 1.39:1 does not, and is therefore never a control's edge. The tightest
place the control line lands is a tab's border against the active tab's own `--surface-active`
fill — exactly 3.00:1, so it passes at the boundary and no further. Any darker fill for the active
tab would fail this pair.

`--line` is deliberately 1.39:1. It separates panels and rows, it never carries a state, and a
separator that clears 3:1 would read as structure the page does not have.

No pair in the table fails. If one ever does, it is reported here rather than fixed by moving the
required ratio.

---

## 8. As built — decisions and deviations

Six points where the shipped page differs from the handoff proposal, each with the reason it does,
and one gap deliberately left open.

- **The graph node is 40 units tall, not 52.** `place` fixes every centre, so height is the only
  lever on clearance: at 52 the committed store's document box overlapped its `s1` spoke by 6.7
  units, and 40 leaves 5.3 while still holding a 10 px type line over a 14 px identifier
  (`viewer/app.js:169-176`).
- **The `Q2` document node does not repeat its chunk count.** The figure's caption already spends
  sessions, chunks and influenced decisions from the same row, and a third line inside the box
  would need a taller one than the spoke clearance allows — no data leaves the page either way.
- **`UNSUPPORTED:no_policy` keeps its colon.** The mockup draws a middle dot, but the chip's
  characters are the token the statement returned; the frame carries the emphasis and the value
  stays byte-identical to the response.
- **A null cell keeps the word `null`, dimmed and italic.** The response's own word is the
  evidence, and an em dash would be a second rendering of an absence the row already stated
  precisely.
- **The edge rules applied for the first time on this migration.** v1's `drawEdge` appended bare
  `line` and `text` nodes, so `svg .edge line` and `svg .edge text` never matched: the edges
  painted in the browser's default black and the hop labels in its default 16 px. The migrated
  `drawEdge` emits the `.edge` group, so `--dim` at 1.5 px and the haloed 14 px label took effect
  on the page's first paint.
- **The four `Unverified` lines are not copied into the viewer.** They are the report's frozen
  contract (`src/autopsy/report.py:58-63`, pinned by `tests/test_report.py`); a second copy in
  HTML would be a source of truth nothing compares. The page keeps its own read-only sentence, and
  the tagline is a slogan, not a completeness claim.

**Open gap: the drawing at phone width.** `MIGRATION.md` names 375 CSS px as a test target, and at
375 the page has no overflow, no clipped cell and no page-level horizontal scroll. The drawing itself
is the open case: it keeps a 34 rem floor and scrolls inside its figure, which renders the 14 px
identifier at about 12 px and the 10 px type at about 8.5 px — legible, but the reader pans. The
cleaner answer is a vertical flow for `Q1B` below 640 px, which would need its own caption (the
current one says "read left to right") and its own determinism check. Not done, on purpose: it is a
layout change to a renderer, and the page is complete and readable without it.

**Rendered verification, by the author.** Observed 2026-12-03 on the author's machine: the page on a
projector (the mineral ground holds, the sage panels stay distinct, the amber verdict does not wash
out); both self-hosted faces painting — the serif headline and the monospace data, not Georgia and
Consolas; 768 and 1024 CSS px with no overflow at either; and a screen-reader pass over the numbered
tabs, the alert and the status line. These are human observations, not automated checks, and no
accessibility auditing tool was run.

---

## 9. Handoff to an external tool

Attach this file. Ask for exactly this:

- one self-contained `.html` per screen: inline CSS and SVG, three font-family stacks as declared
  above, **no external URL of any kind**;
- the tokens by name, never by value; the five patterns P1–P5, one per screen, alternating;
- real content ranges: a 13-column table, 11 sessions, a graph of 80 nodes and 128 relationships,
  a 40 px headline at most once per screen, and `_no rows_` as a designed state;
- the three pre-data states: **store not served** (with the exact `relate serve` command on
  screen), **statement failed** (code and message), **no rows**;
- no dark theme, no shadows, no gradients, no colored card borders, no ruled headings, no icons in
  circles, no emojis.

`design/system.html` is the local version of that request, and the rule it demonstrates applies to
any answer: a row it shows is a **design fixture** and says so on the page. No fixture reaches
`viewer/`, where every string is either the store's or the page's own label (N1).

Reject the result and ask again for static HTML if it arrives as a React component, a Tailwind
class soup, an icon set, or a page that fetches anything.
