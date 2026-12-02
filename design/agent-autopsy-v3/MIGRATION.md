# Agent Autopsy — v3 implementation handoff

## Authority and scope
Read AGENTS.md, DESIGN.md, current design/system.md, viewer/styles.css, viewer/app.js, viewer HTML, queries/ and relevant tests first. The supplied system-v3.md defines the proposed visual changes; tokens-v3.css is the token reference; system-v3.html is a static component reference, not production code. Preserve repository invariants and report any conflict before changing behavior. Do not copy fixture rows into the viewer.

## Implementation order
1. Inspect current branch and working tree; preserve unrelated changes. Determine whether viewer still uses v1 or has migrated to v2. Identify existing font files, selectors, data rendering and tests.
2. Merge v3 tokens into the existing canonical stylesheet; avoid duplicate CSS sources. Retain existing local font stacks and licenses; use fallbacks when files are absent. No downloads required.
3. Add restrained wordmark and inline graph logo. Keep the slogan optional and distinct from live evidence; do not imply exhaustive trace capture. Keep query questions and Q1/Q2/Q3 identifiers intact.
4. Restyle query navigation, graph nodes, verdict labels, tables, fields, figures, findings and provenance. Use type + identifier in graph nodes when legible; preserve edge relationships, labels, deterministic layout and meaning. Add no new data fields. Maintain actual query outputs, nulls and error messages.
5. Update canonical design/system.md and design/system.html together to reflect the final implementation; keep the visual reference separate from runtime. Update only tests genuinely affected by visual structure; never weaken behavioral or security assertions.
6. Run existing test suite using repository instructions. Inspect all three queries plus graph overview, empty results, failed statement and unavailable store. Test keyboard navigation, focus, reduced motion, narrow widths and wide tables. Check contrast and report projector testing as unverified unless actually performed.

## Non-negotiable acceptance criteria
- No changes to trace schema, builder, store, policy logic, Cypher semantics, query result meaning or deterministic layout algorithm just for styling.
- Read-only; loopback only; no external traffic, CDN, framework, dependency or build step. SVG inline if required. SVG namespace identifiers are not network requests.
- No fabricated data, metrics, model categories, success indicators or stronger certainty than the report. Preserve four Unverified lines. Covered remains reserved unless the store actually returns it.
- Clear verdict words and reasons; red only for VIOLATES and failed request; amber for UNSUPPORTED. Never encode state only by color.
- Light mineral ground, sage surfaces, petrol accent; no gradients, shadows, glow or colored panel borders. Rectangular verdicts; 2–4 px radii. Use control-line only for meaningful control boundaries, not decorative panels.
- Preserve keyboard operability and programmatic selection state. No page-level horizontal overflow; tables may scroll internally. No clipped content. Maintain readability at 1440, 1024, 768 and 375 CSS pixels as test targets.
- Body and label text contrast >=4.5:1; essential control boundaries and focus indicator contrast >=3:1 against adjacent colors. Check actual pairs. If necessary adjust token usage without changing semantic meaning.
- No invented pass claims. Report tests run, outcomes, screenshots if available, changed files, deviations and remaining limitations.

## Deliverable
Implement in the actual repository, not a second demo app. Provide concise change summary and verification evidence. Do not commit or push unless explicitly requested.

## Actual v1 stylesheet audit (supplied viewer/styles.css)

The supplied baseline is dark v1. The token file alone cannot migrate it. Replace the existing root declaration rather than appending competing declarations. `--panel` is a temporary alias for `--surface`; migrate consumers and remove the alias after checking HTML and JS references.

| Existing selector | Required change |
| --- | --- |
| body, header/main/footer, h1/h2/h3, .sub | Use v3 type scale, serif headings, sans prose, 72rem content width and spacing tokens. |
| code, pre, td.num, footer | Use mono stack; preserve tabular numbers. |
| nav button | Neutral control boundary (`--control-line` where necessary), surface fill, radius token, visible focus. |
| nav button:hover, nav button.active | Remove accent border changes; replace #202634 with surface-active; use accent text for selection and preserve programmatic selection. |
| #banner, #banner.bad | Remove colored borders and thick left border; replace #241f13 and #241618 with warn-bg and bad-bg respectively; keep body ink and explicit state label. |
| #banner pre | Replace #00000055 with bg. Preserve exact commands and scrolling. |
| #params input, #params select | Use bg, control-line, mono values and visible focus; keep label association. |
| tbody tr:hover | Replace #ffffff06 with surface-active. |
| table, th, td, .table-wrap | Use dense/label scale and spacing tokens; retain internal horizontal scrolling for 13 columns. |
| figure, figcaption | Use surface, neutral line, radius and spacing tokens. |
| svg .node rect | Replace #202634 with surface-active; retain accent stroke. |
| svg .node text | Use mono; verify text fits actual node geometry before increasing size. |
| svg .edge line | Replace #8b93a3 with dim; inspect arrowhead fills in actual SVG/JS. |
| svg .edge text | Replace #1b1d26 halo with surface; preserve paint-order and readable labels. |
| footer | Replace #0d0e13 with surface; keep provenance and ensure fixed footer never obscures content when text wraps. |
| all interactive controls | Add 2px focus ring with 2px offset; reduced-motion override if transitions are used. |

Inspect inline styles, SVG attributes and JS-generated markup for remaining dark colors and font sizes. No claim is made about those files because they were not supplied. Do not change graph positioning algorithm for aesthetics. New node hierarchy and verdict markup may require small presentation-only HTML/JS changes; verify tests and data bindings.
