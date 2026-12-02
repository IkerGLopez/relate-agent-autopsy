# Prompt for the coding agent

Implement Agent Autopsy's proposed v3 visual identity: Digital Forensic Editorial / Forensic Laboratory.

Read this handoff directory in full, especially system-v3.md, MIGRATION.md, tokens-v3.css, system-v3.html and logo.svg. Inspect the repository's AGENTS.md, DESIGN.md, current design system, viewer implementation and tests before editing. Treat the Markdown specification and migration acceptance criteria as authoritative for visual changes, subject to existing repository invariants. The HTML is a visual reference only; never copy fixture data into runtime.

Execute the migration in the existing viewer. Adopt the mineral/sage/petrol palette, rectangular components, numbered query navigation, graph-derived brand mark, evidence-node hierarchy, and stronger editorial typography and real-result hierarchy. Retain current local fonts unless there is a concrete reason to change them. Preserve the existing semantic verdict colors, real query questions, exact data, provenance, read-only operation and deterministic graph behavior. Do not add a framework, dependencies, external network requests, fabricated evidence, new metrics or schema changes.

First establish the actual baseline and identify any conflicts. Then implement the visual changes, synchronize the canonical design documentation, and run the acceptance checks in MIGRATION.md. Do not silently relax existing technical constraints. If a design preference conflicts with an invariant, preserve the invariant and report the deviation. Do not stop at a proposal unless implementation is genuinely blocked.

Return the changed files, tests and actual results, any screenshots you can obtain, decisions made, and unresolved limitations. Do not claim that projector or accessibility checks passed if they were not performed. Do not commit or push unless asked.
