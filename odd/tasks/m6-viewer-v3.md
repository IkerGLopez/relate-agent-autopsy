# Viewer v3 — Digital Forensic Editorial

Adopt the v3 visual identity inside the existing static viewer (`viewer/`), then bring the
canonical design documentation in line with what actually ships. Presentation only: no change to
the trace schema, the builder, the store, the Cypher or the meaning of any result row.

Spec: this file, S1-S18. Work: T2-T9. No commit or push unless the human asks (S17).

## Specs

- **S1** "La nueva paleta mineral, salvia y verde petróleo." Light mineral ground, sage surfaces,
  petrol accent — the values in `design/agent-autopsy-v3/tokens-v3.css`, which is the token
  reference (`#f7f9f5 #eaf0ea #dce8df #cdd8ce #77877d #172c27 #505b55 #28594e`, plus the outcome
  states).
- **S2** "Una identidad visual propia, incluyendo el isotipo y el wordmark." The supplied
  `design/agent-autopsy-v3/logo.svg` graph mark, inline, paired with a restrained uppercase
  wordmark. The mark is brand, never evidence geometry.
- **S3** "Una composición editorial con mayor personalidad y jerarquía tipográfica." Serif for
  claims, sans for the interface, monospace for anything the store produced; display scale used
  once per page.
- **S4** "Una navegación numerada que identifique claramente las tres consultas." Numbered
  investigation tabs that keep the three original query questions and Q1/Q2/Q3 identifiers.
  Selection is discernible without hue, and `aria-current` carries it programmatically.
- **S5** "Nodos del grafo con una jerarquía visual diferenciada entre tipo e identificador."
  The entity type small above, the identifier at full size below, wherever the result row carries
  both. A row that carries only a label gets no invented identifier.
- **S6** "Veredictos rectangulares en lugar de etiquetas de tipo píldora." `border-radius: 2px`
  chips, the verdict word and its reason verbatim, semantic colour preserved, `--bad` still limited
  to `VIOLATES` plus a failed request.
- **S7** "Mayor protagonismo visual para los resultados relevantes y las evidencias." Section
  hierarchy, per-statement row counts, and the verdict/evidence cells carry the visual weight.
- **S8** "Una revisión coherente de tablas, formularios, alertas, figuras y estados vacíos."
  Each of those five surfaces is restyled as one system, not patched.
- **S9** "Every claim must be traceable to evidence. Every design element must serve its
  comprehension." No decorative chart, legend, badge or gradient.
- **S10** "No modifiques la lógica de negocio, el esquema de trazas, el builder, las consultas
  Cypher ni la semántica de los datos por razones estéticas."
- **S11** "No introduzcas frameworks, dependencias externas, peticiones de red adicionales, datos
  inventados ni métricas que el store no pueda proporcionar." Self-hosted fonts only, no CDN, no
  build step, no fabricated row, no metric no statement answers.
- **S12** "El HTML proporcionado es una referencia visual, no una fuente de datos para el viewer."
  No fixture row from `system-v3.html` reaches `viewer/`.
- **S13** "La migración no debe limitarse a sustituir el bloque `:root`." Every dark colour the v1
  selectors hard-code, every independent type size and every `--panel` consumer is migrated, and
  inline SVG attributes and JS-generated markup are inspected for the same.
- **S14** "Utiliza `tokens-v3.css` como referencia... No mantengas dos fuentes de verdad para los
  tokens." One token block, in `viewer/styles.css`. The transitional
  `--panel: var(--surface)` alias does not survive.
- **S15** "Conserva las clases, identificadores y contratos utilizados por JavaScript y los tests,
  salvo cuando sea imprescindible modificarlos para implementar la nueva presentación."
  `#presets #params #banner #output #status`, `data-preset`, `.active`, `.table-wrap`, `.node`,
  `.num`, `.null`, `.empty` and the four statement keys stay.
- **S16** "La implementación final debe ser coherente con la identidad visual v3, no una
  adaptación parcial del tema oscuro anterior."
- **S17** "Do not commit or push unless asked." (`MIGRATION.md`, `PROMPT.md`.)
- **S18** "actualiza la documentación canónica y realiza las comprobaciones pertinentes."
  `design/system.md` and `design/system.html` describe v3 as built, in lockstep.

## Tasks

- T1 — baseline and conflicts. done.
- T2 — three structural tests in `tests/test_viewer.py`: one token block with no orphan alias and no
  undeclared `var()`, no colour literal outside that block, and nothing but loopback reaches the
  network. Observed RED first.
- T3 — `viewer/styles.css` rewritten on the v3 tokens. No `--panel`, no colour literal outside
  `:root`, both self-hosted faces declared.
- T4 — `viewer/index.html`: inline mark, wordmark, tagline, numbered tabs, `aria-current`,
  `role="alert"` banner, `role="status"` footer.
- T5 — `viewer/app.js`: two-slot nodes, `g.edge` wrapper (the v1 stylesheet's edge rules never
  matched the markup), rectangular verdict chips, step header with its row count, figure
  `aria-label`.
- T6 — `design/agent-autopsy-v3/tokens-v3.css`: drop the alias, name the canonical file.
- T7 — `design/system.md` v3 as built.
- T8 — `design/system.html` v3 as built.
- T9 — `AGENTS.md`: `viewer/` and `design/` in the layout, and the stylesheet as the token source.
- T10 — verification: full suite, acceptance greps, computed contrast, state-by-state review.

## Log

- **L1** (human, verbatim)

  > Quiero implementar una nueva identidad visual para Agent Autopsy: **v3 — Digital Forensic
  > Editorial / Forensic Laboratory**.
  >
  > He incorporado un paquete de diseño en `design/agent-autopsy-v3/`. Lee todos sus archivos
  > antes de comenzar:
  >
  > - `system-v3.md`: especificación del nuevo sistema de diseño.
  > - `system-v3.html`: referencia visual de estilos y componentes.
  > - `tokens-v3.css`: variables CSS propuestas.
  > - `logo.svg`: nuevo isotipo.
  > - `MIGRATION.md`: plan de implementación y criterios de aceptación.
  > - `PROMPT.md`: instrucciones complementarias.
  >
  > Revisa también `AGENTS.md`, `DESIGN.md`, el sistema de diseño anterior, la implementación
  > actual del viewer y los tests relevantes.
  >
  > El objetivo es adoptar la nueva identidad visual en el viewer existente, no crear una
  > aplicación independiente ni limitarse a cambiar los colores.
  >
  > Implementa:
  >
  > 1. La nueva paleta mineral, salvia y verde petróleo.
  > 2. Una identidad visual propia, incluyendo el isotipo y el wordmark.
  > 3. Una composición editorial con mayor personalidad y jerarquía tipográfica.
  > 4. Una navegación numerada que identifique claramente las tres consultas.
  > 5. Nodos del grafo con una jerarquía visual diferenciada entre tipo e identificador.
  > 6. Veredictos rectangulares en lugar de etiquetas de tipo píldora.
  > 7. Mayor protagonismo visual para los resultados relevantes y las evidencias.
  > 8. Una revisión coherente de tablas, formularios, alertas, figuras y estados vacíos.
  >
  > El nuevo diseño debe conservar el rigor, la trazabilidad y la filosofía del proyecto:
  >
  > > Every claim must be traceable to evidence. Every design element must serve its
  > > comprehension.
  >
  > No modifiques la lógica de negocio, el esquema de trazas, el builder, las consultas Cypher ni
  > la semántica de los datos por razones estéticas.
  >
  > No introduzcas frameworks, dependencias externas, peticiones de red adicionales, datos
  > inventados ni métricas que el store no pueda proporcionar.
  >
  > El HTML proporcionado es una referencia visual, no una fuente de datos para el viewer.
  >
  > Antes de implementar, analiza el estado actual y detecta posibles conflictos. Después, ejecuta
  > la migración siguiendo `MIGRATION.md`, actualiza la documentación canónica y realiza las
  > comprobaciones pertinentes.
  >
  > Si alguna recomendación estética entra en conflicto con una restricción técnica del proyecto,
  > prioriza la restricción técnica y explica la decisión.
  >
  > No te limites a presentar un plan: implementa los cambios y verifica el resultado.
  >
  > Al finalizar, indica qué archivos has modificado, qué pruebas has realizado, qué decisiones has
  > tomado y qué aspectos quedan pendientes de verificar.

- **L2** (human, verbatim)

  > El paquete de diseño v3 ha sido actualizado tras analizar el contenido real de
  > `viewer/styles.css`.
  >
  > Presta especial atención a la sección "Actual v1 stylesheet audit" de `MIGRATION.md`.
  >
  > La migración no debe limitarse a sustituir el bloque `:root`. El CSS actual contiene colores
  > oscuros codificados directamente en los selectores, tamaños tipográficos independientes y
  > referencias a `--panel` que deben migrarse a los nuevos tokens.
  >
  > Revisa también el HTML y el JavaScript que generan los elementos SVG, ya que podrían contener
  > atributos visuales que no estén definidos en la hoja de estilos.
  >
  > Utiliza `tokens-v3.css` como referencia para actualizar la hoja de estilos existente. No
  > mantengas dos fuentes de verdad para los tokens.
  >
  > El alias `--panel: var(--surface)` es exclusivamente transitorio. Elimínalo una vez migradas
  > todas sus referencias.
  >
  > Conserva las clases, identificadores y contratos utilizados por JavaScript y los tests, salvo
  > cuando sea imprescindible modificarlos para implementar la nueva presentación.
  >
  > La implementación final debe ser coherente con la identidad visual v3, no una adaptación
  > parcial del tema oscuro anterior.

- **L3** (baseline, observed) `viewer/styles.css` is v1 dark and 113 lines. Six colour literals live
  in selectors (`#202634` twice, `#241f13`, `#241618`, `#00000055`, `#ffffff06`, `#0d0e13`,
  `#8b93a3`, `#1b1d26`), `--panel` has five consumers, and no `@font-face` exists. `app.js` carries
  three inline SVG colours (`#8b93a3` twice, and the marker path). **Defect found:** `drawEdge`
  appends bare `line`/`text` nodes, so the v1 rules `svg .edge line` and `svg .edge text` never
  matched anything — the edges rendered as default black, with unlabelled 16 px text. **Second
  defect found:** `showValue` emits `span.null` while the stylesheet only styled `td.null`, so a
  null cell was never dimmed. `tests/test_viewer.py` couples to no class, id or DOM shape: it pins
  the four statements verbatim, their key order, the absence of a write keyword in `app.js` +
  `index.html`, three transport literals, the absence of a Node artefact, and the two literal asset
  references. `DESIGN.md` §5 governs read-only/loopback/no-framework and says nothing about CSS,
  fonts or colour, so the visual contract is `design/system.md`.
- **L4** (decision) The four `Unverified` lines of `src/autopsy/report.py` are not copied into the
  viewer. They are the report's frozen contract, asserted by `tests/test_report.py`; a second copy
  in HTML would be a second source of truth that nothing compares. The page instead keeps its
  existing read-only provenance sentence, and the tagline is presented as a slogan, not as a
  completeness claim.
- **L5** (decision) `UNSUPPORTED:no_policy` keeps its colon. The reference mockup draws
  `UNSUPPORTED · no_policy`, but the value is a store token; the chip frame carries the emphasis and
  the characters stay the ones the statement returned.
- **L7** (decision) The document node in Q2 no longer repeats its chunk count inside the box: the
  row's own caption already states sessions, chunks and influenced decisions, and the two-slot node
  cannot hold a third line without a taller box. No data leaves the page.
- **L8** (evidence, geometry) The first node box was 52 units tall, and measuring it against the
  committed store's own row found a real defect: `place("doc:doc-poison")` and `place("session:s1")`
  put those two boxes 6.7 units inside each other. At 40 units the same measurement leaves 5.3 and
  still holds a 10px type line over a 14px identifier, so 40 is the height. `place` is unchanged.
- **L9** (evidence, layout) Rendered in Chrome at 1440×900, 1440×2300 and a 375 CSS px viewport, on
  the live loopback endpoint: `document.documentElement.scrollWidth` equals `clientWidth` at 512 and
  at 375, and the only element wider than the viewport is the 13-column table inside `.table-wrap`,
  which is the designed internal scroll. The first 375 capture looked clipped and was not: Chrome
  clamps a headless window to 512 CSS px, so the image was a 512 px viewport cropped to 375.
- **L10** (decision) `--bad` keeps two *states* — the `VIOLATES` verdict and a failed request — and
  the failed request is rendered in the two places it natively appears (the banner's leading word and
  the footer's status word), which always fire together from the same branch. Recorded in
  `design/system.md` §1 so a reader can disagree with one line rather than discover it.
- **L11** (verification) Three structural tests join `tests/test_viewer.py`: one token block with no
  orphan alias and no undeclared `var()`, no colour literal outside that block, and no absolute URL
  but the loopback endpoint and the SVG namespace. All three were observed RED against the v1
  stylesheet (`--panel` present, `#202634` outside the block) and are GREEN after the migration. The
  v1 stylesheet's `svg .edge *` rules had never matched anything, because `drawEdge` emitted no
  `.edge` group; the migrated markup is the first paint they apply to.
- **L12** (verification) Full suite: 217 passed. A run that shows 22 failures in `test_verify.py`
  while a `relate serve` process holds `store/autopsy.rl` is the open store, not the change: with the
  server stopped, `test_verify.py` is 13 passed.
- **L13** (review) Native review approved: lineage `review-8a5773482cad8b39`, tier medium, ten paths,
  2,267 changed lines, lens `readability`; authority consumed by the acknowledgement. Three advisory
  findings, none blocking. R2-001 was checked and is not a defect: `chain[0]` is `labels(n)[0]`, so
  the type slot does carry the entity type. R2-002 was real and fixed — the serif ships one face, so
  `.sub` now declares 600 instead of asking for a 400 the files cannot answer (no visual change: the
  browser was already using the 600 face). R2-003 was real and closed with
  `test_the_design_reference_declares_the_same_tokens_as_the_stylesheet`, verified by mutating one
  hex and watching it fail. Both fixes post-date the acknowledgement and are therefore not covered
  by that review. The `reliability` lens was rejected by the provider at START (`lenses-invalid`,
  zero lineages); the review ran on `readability` alone, not by choice.
- **L14** (evidence, by the author) The four observations no automated check can make were made by
  the author on 2026-12-03 and all passed: projector, both self-hosted faces painting, 768 and 1024
  CSS px, and a screen-reader pass. 218 tests green after the last edit.
