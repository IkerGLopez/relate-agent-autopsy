---
design_system: v3
project: Agent Autopsy
status: proposed handoff; implementation not verified
supersedes: v2 upon adoption
---

# Design system — Agent Autopsy

The page has one job, and every rule below serves it:

> **The page is an evidence surface, not a dashboard.** Every claim must be traceable to evidence. Every design element must serve its comprehension.
> Brand elements are permitted if clearly distinguishable from evidence; no invented facts.

Audience: a hackathon jury looking at the page for about three minutes, often on a projector,
reading in the author's second language. That audience is why the surface is light, the type is
large, and the layout never asks a reader to hunt.

**History.** v1 was dark; v2 adopted a light editorial direction. v3 proposes Digital Forensic Editorial / Forensic Laboratory. The current repository must be inspected before implementation.

---

## 1. Palette

Light mineral ground, sage surfaces, petrol-green accent. Values were chosen against the measured ratios in
section 7, not by eye.

| Token | Value | Usage |
| --- | --- | --- |
| `--bg` | `#f7f9f5` | the page ground — mineral white; validate on a projector |
| `--surface` | `#eaf0ea` | panels, figures, table headers, quiet blocks |
| `--surface-active` | `#dce8df` | the active preset, the KPI block, a node's fill |
| `--line` | `#cdd8ce` | quiet separators and panel edges |
| `--control-line` | `#77877d` | essential input/control boundaries |
| `--ink` | `#172c27` | primary text and data values |
| `--dim` | `#505b55` | secondary text: labels, captions, null cells, provenance |
| `--accent` | `#28594e` | links, the active state, the graph node stroke, a restrained accent, repeated only for consistent roles |

`--accent` is a deep petrol green. On a light ground it carries the authority a mid-blue loses,
and it measures 7.54:1 on `--bg`, which lets it act as both a mark and a text color without a
second token.

### Negative and outcome states

| Token | Value | Usage |
| --- | --- | --- |
| `--bad` | `#a3231f` | the failure color. **Budget: two active uses, no more** |
| `--bad-bg` | `#f9e5e3` | the fill behind `--bad` |
| `--warn` | `#8a5300` | `UNSUPPORTED` verdicts and non-fatal advisory notes |
| `--warn-bg` | `#f7eed7` | the fill behind `--warn` |
| `--ok` | `#1f6f4a` | `covered` — reserved; no current statement returns it |
| `--ok-bg` | `#e5f0e9` | the fill behind `--ok` |
| `--focus` | `#28594e` | the focus ring, and only the focus ring |

**The `--bad` budget is exactly two:** the `VIOLATES` verdict, and a failed request banner.
Adding a third means removing one. A color that marks everything marks nothing, and a jury
cannot learn a signal that appears in five places on the first screen.

`--warn` and `--bad` are not interchangeable. `UNSUPPORTED` means *nothing authorized this*;
`VIOLATES` means *something authorized it and the effect exceeded it*. Those are two different
findings (`DESIGN.md` §2.4), so they get two different colors.

### There is no categorical palette

The obvious thing to add here is a set of hues for series — one per model, one per session.
**This store has no such dimension.** `Session.model` holds `replay:fixture-1` for every session;
nothing records GPT, Sonnet, or any product line. Coloring four model families would encode a
fact the page cannot source, which is prohibition N3.

What the store *does* have is three closed enums, and those are what color may encode:

| Dimension | Values | Encoding |
| --- | --- | --- |
| verdict (`Q3`) | `UNSUPPORTED:*`, `VIOLATES:amount_exceeds`, `covered` | `--warn`, `--bad`, `--ok` |
| witness (`INFLUENCED.witness`) | `context`, `cited` | `--accent` for `context`; `--dim` for `cited` |
| session | `s1`, `s2`, `s3` | **no hue.** The identifier in monospace, `--ink` |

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
| `viewer/fonts/source-serif-4-600.woff2` | 51,868 | `f018e93afd78ea51` | `LICENSE-source-serif-4.md` (SIL OFL 1.1, Adobe) |
| `viewer/fonts/ibm-plex-mono-400.woff2` | 14,648 | `7ced53420784c93c` | `LICENSE-ibm-plex.txt` (SIL OFL 1.1, IBM) |

66,516 bytes total, latin subset only, fetched from the Google Fonts static host on 2026-12-03
(`sourceserif4/v15`, `ibmplexmono/v23`). No network call happens at render time, so this keeps
prohibition N18 (no external URL) intact and needs no package manager to install.

Only weight 400 of the mono exists, so **no mono rule may ask for 500 or 700**: the browser would
synthesize a face that is not in the file. Hierarchy in monospace comes from size and from
`--ink` versus `--dim`.

The block the stylesheet will use, verbatim:

```css
@font-face { font-family: "Source Serif 4"; font-style: normal; font-weight: 600;
             font-display: swap; src: url("fonts/source-serif-4-600.woff2") format("woff2"); }
@font-face { font-family: "IBM Plex Mono"; font-style: normal; font-weight: 400;
             font-display: swap; src: url("fonts/ibm-plex-mono-400.woff2") format("woff2"); }
```

`viewer/styles.css` does not carry it yet: that file still implements v1, dark and sans-only. The
fonts land there when the redesign lands, in the same work unit as the tokens.

### Scale (base 16 px)

| Token | Value | Family | Usage |
| --- | --- | --- | --- |
| `--fs-display` | `2.5rem` / 40px | serif 600 | the screen headline, once per page |
| `--fs-title` | `1.625rem` / 26px | serif 600 | a query section heading |
| `--fs-lede` | `1.375rem` / 22px | serif 400 | the reading view's opening sentence |
| `--fs-body` | `1.0625rem` / 17px | sans 400 | prose in a dense view |
| `--fs-dense` | `1rem` / 16px | sans 400 | table cells, buttons, inputs |
| `--fs-label` | `0.875rem` / 14px | sans 600 | field labels, captions, footers, graph labels |

Line height: `1.15` display, `1.25` title, `1.5` lede, `1.55` body, `1.4` dense, `1.35` label.

The two registers are deliberate: **editorial views read at 22 px**, **dense views read at 16–17 px**.
A table with thirteen columns cannot carry 22 px cells, and a section opener should not be set at
16 px. Choosing per view is the rule; picking one number for everything is the mistake.

---

## 3. Layout

| Token | Value | Usage |
| --- | --- | --- |
| `--sp-1` | `4px` | inside a chip |
| `--sp-2` | `8px` | between adjacent controls |
| `--sp-3` | `12px` | table cell padding |
| `--sp-4` | `16px` | inset of a panel |
| `--sp-5` | `24px` | **the outer page margin**, and the block rhythm |
| `--sp-6` | `32px` | between a heading and its content |
| `--sp-7` | `48px` | between one section and the next |
| `--sp-8` | `64px` | above the footer |

Page: `--sp-5` (24 px) side margin at every width, content left-aligned against a `72rem`
measure, single column unless a pattern below says otherwise. Nothing scrolls horizontally at
the page level; a wide element owns its scroll inside its own figure.

### The five patterns

Every screen picks one dominant pattern; supporting patterns may be combined when they clarify the same finding. They alternate on purpose, so three screens do not arrive as three
tables.

| Pattern | Shape | Screen it fits |
| --- | --- | --- |
| **P1 — canvas and one sentence** | full-width figure, one headline above it, one sentence below | the store as a graph: 27 nodes, and the one thing it proves |
| **P2 — clean table** | one table, no chrome, headers at `--fs-label` | `Q3`: which decisions have no valid policy |
| **P3 — asymmetric grid** | 1/3 text or filters, 2/3 evidence | `Q1A`: the cited chunk on the left, the decision and its path on the right |
| **P4 — figure and context line** | one number at `--fs-display`, one line under it naming its source | `2 of 3 sessions`, `1 of 3 decisions`, `27 nodes · 34 relationships` |
| **P5 — short text block** | prose only, no image, no panel | provenance, and the four `## Unverified` lines |

**P4 has one hard condition:** the number must be a count a statement returned, and the context
line must name the statement. `2 of 3 sessions` passes. `Graph health: 94%` is prohibition N3.

---

## 4. Radius, elevation, motion

| Token | Value | Usage |
| --- | --- | --- |
| `--r-sm` | `2px` | inputs, chips, inline code |
| `--r-md` | `4px` | figures, panels |
| `--r-full` | `999px` | reserved; not used for verdict chips |
| `--dur` | `120ms` | hover, focus, active — the only transitions that exist |
| `--ease` | `cubic-bezier(.2, .6, .2, 1)` | with `--dur`, nothing else |

**Elevation: none.** No shadow, no blur, no glow, anywhere. On a light ground a panel is
separated by `--surface` and a one-pixel `--line`; a shadow is prohibition N21.

---

## 5. Components

| Component | Rule |
| --- | --- |
| **Preset button** | `--surface` fill, 1 px `--line` border, `--fs-dense` sans, left-aligned text, full width on narrow screens. Active: `--surface-active` fill and `--accent` text. The whole surface is the hit target. **No colored card border** (N20). |
| **Section heading** | `--fs-title` serif 600, `--ink`, `--sp-6` above, `--sp-3` below. No ornamental underline or accent bar. A neutral rule is permitted only for structural separation (N19). Space does the separating. |
| **Table** | Headers `--fs-label` sans 600 in `--dim`, uppercase tracking `.06em`; cells `--fs-dense`; padding `--sp-3 --sp-4`; row separator `--line`. Numeric cells monospace with `tabular-nums`. A null is an em dash in `--dim` italic, never blank. Wrapped in `.table-wrap` with `overflow-x: auto`. |
| **Figure + SVG** | `--surface` fill, `--line` border, `--r-md`, `--sp-5` inset. Nodes: `--surface-active` fill, `--accent` 1.4 px stroke, monospace `--fs-label` caption inside. Edges: `--dim` 1.5 px with one arrowhead per hop. `figcaption` names the row it draws, at `--fs-label`. |
| **Verdict chip** | `--r-sm`, `-bg` fill, matching text color, `--fs-label` mono. It always carries the word: `UNSUPPORTED · no_policy`. Never a bare colored dot (N8). |
| **Alert** | `-bg` fill, **neutral** `--line` border, leading word in the state color, body in `--ink`, the exact fixing command in a `--bg` block with `--r-sm`. It states what failed **and** the command that fixes it. A banner that cannot name its fix is not finished. |
| **Field** | Label above the control at `--fs-label` in `--dim`; control `--bg` fill, `--control-line` border, `--r-sm`, mono value. |
| **Footer** | Fixed, `--surface`, `--line` top rule, `--fs-label` sans 600 in `--dim`, monospace counts. It reports what ran and how many rows came back. |
| **Focus** | 2 px `--focus` ring, 2 px offset, on every interactive element. Never `outline: none` without a replacement. |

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
3. **A metric no statement answers.** `27 nodes` is evidence because `relate info` reports it.
   `Graph health: 94%`, `confidence: high`, a completeness ring: forbidden.
4. **More certainty than the report.** `src/autopsy/report.py:58-63` fixes four lines of what is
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
   draw-on-load. Positions come from a hash (`viewer/app.js:121`); a reload is bit-identical and
   that determinism is a test.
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
    beacon. `tests/test_viewer.py:72` enforces this.
19. **Ornamental rules under titles.** Neutral structural separators are allowed when they clarify grouping; no accent bars or ornamental rules.
20. **Cards with a colored border.** A panel's border is `--line`, always. State color lives in
    the fill and in the word, never in the frame.
21. **Drop shadows, gradients, blur, glow, textures, parallax.** None of them are elevation
    here; a panel is separated by surface and rule.
22. **Icons enclosed in circles**, badges, and any round frame drawn only to contain a glyph.

---

## 7. Contrast, measured

Computed with the WCAG 2.1 relative-luminance formula, not asserted:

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
| `#a3231f` bad | `#f9e5e3` bad-bg | 6.16:1 | 4.5 |
| `#8a5300` warn | `#f7eed7` warn-bg | 5.48:1 | 4.5 |
| `#1f6f4a` ok | `#e5f0e9` ok-bg | 5.24:1 | 4.5 |
| `#28594e` focus | `#f7f9f5` bg | 7.54:1 | 3.0 |
| `#cdd8ce` line | `#f7f9f5` bg | 1.39:1 | 1.0 (non-text separation) |

The listed text pairs exceed 4.5:1. Neutral separators are decorative only; essential control boundaries need 3:1 against adjacent colors (use --control-line). Validate actual rendered states and focus separately.

---

## 8. Handoff to an external tool

Attach this file. Ask for exactly this:

- one self-contained `.html` per screen: inline CSS and SVG, three font-family stacks as declared
  above, **no external URL of any kind**;
- the tokens by name, never by value; the five patterns P1–P5, one dominant pattern per screen, with supporting patterns as needed;
- real content ranges: a 13-column table, 3 sessions, a graph of 27 nodes and 34 relationships,
  a 40 px headline at most once per screen, and `_no rows_` as a designed state;
- the three pre-data states: **store not served** (with the exact `relate serve` command on
  screen), **statement failed** (code and message), **no rows**;
- no dark theme, no shadows, no gradients, no colored card borders, no ornamental heading rules, no
  icons in circles, no emojis.

Reject the result and ask again for static HTML if it arrives as a React component, a Tailwind
class soup, an icon set, or a page that fetches anything.


## 9. v3 identity and component extensions

- Name: Agent Autopsy. Direction: Digital Forensic Editorial / Forensic Laboratory.
- Brand line: “Every decision leaves a trace.” Treat it as a slogan, not a verified completeness guarantee. Optional supporting copy: “Reconstruct the decision. Follow the evidence.”
- Logo: supplied `logo.svg`, abstract graph mark; never use it as evidence geometry. Inline it if the repository forbids asset URLs. Pair with a restrained uppercase wordmark, accessible name Agent Autopsy.
- Navigation: retain Q1/Q2/Q3 and original query questions. Use numbered investigation tabs, not a mandatory sequential workflow. Active selection must be discernible without hue (weight, label and aria-current or appropriate tab semantics).
- Evidence nodes: show type and actual identifier on separate lines where space allows. Extra metadata only when returned by the query. Preserve deterministic geometry, edge labels, witnesses and accessible descriptions; never invent categories or color sessions.
- Verdicts: compact rectangular labels, explicit exact verdict and reason; preserve existing semantic colors and two-use failure budget. Covered stays reserved until returned.
- Findings: large serif counts with denominator and source context, no extra metrics. Keep unverified statements visible.
- Typography: retain current local Source Serif 4 / system sans / IBM Plex Mono as the shipping baseline. Newsreader and IBM Plex Sans are optional future experiments requiring local licensed assets and comparison; not prerequisites.
- Use --control-line for essential boundaries; --line for decorative dividers. Keep keyboard focus distinct.
- Prototype HTML contains illustrative fixtures copied from v2 for component review only. Never copy those into runtime. Actual data, error strings, query text and provenance must come from existing sources.
