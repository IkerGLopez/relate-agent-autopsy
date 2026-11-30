"""The regeneration check: is the committed bundle what the committed sources rebuild?

Why this exists as its own command: `store/autopsy.rl` is the deliverable (`PLAN.md` §2,
constitution §I), and a delivered file that no test regenerates is a file nobody can trust to match
its sources.
`CONSTITUTION.md` §4(d) names this block; `PLAN.md` §3 M4 asks for the command that answers it.

Four rules decide the shape of the code:

- **Rebuild into a temporary directory, never in place.** `verify` reports; it does not produce the
  artefact it is checking. A store rewritten by its own verification would pass by construction and
  destroy the evidence on the way.
- **Compare normalized rows, never the bundle's bytes.** Two stores that mean the same thing are two
  files (`DESIGN.md` §2, `PLAN.md` D5), and the committed bundle was never promised byte-stable.
- **Normalize order and nothing else.** Row order and the order inside a `collect(DISTINCT …)` cell
  are not part of an answer (`DESIGN.md` §3 Q2, §6.5); a changed value, a missing row or a different
  count are. Removing any more would turn the check into one that always passes.
- **Compare what the demo shows.** The statements, their parameters and their columns come from
  `report.SECTIONS`, so the report and the check cannot drift into two ideas of the demo.

The store takes an exclusive lock, so every statement runs sequentially, against one bundle at a
time (observed: two concurrent readers answer ``storage locked``, exit 5).
"""

from __future__ import annotations

import json
import tempfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from autopsy import queries, report
from autopsy.build import build_store
from autopsy.store import counts

#: The sources the committed bundle claims to come from: `build`'s own defaults, for the same
#: reason. A different set of sources would be a different store, and `verify` has no flag to ask
#: for one (`PLAN.md` §3 M4's DoD says "the committed traces").
STORE = report.STORE
TRACES = report.TRACES
CORPUS = Path("corpus")
POLICIES = Path("policies") / "policies.json"


@dataclass(frozen=True)
class Verification:
    """One answer, complete enough to report: what matched, what did not, and by how much."""

    store: Path
    equal: bool
    committed_counts: Mapping[str, int]
    rebuilt_counts: Mapping[str, int]
    differences: tuple[str, ...]
    statements: int


def json_canonical(value: Any) -> str:
    """One JSON encoding, so two equal structures cannot print differently."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def normalize_rows(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """One statement's rows in the only form two stores can be compared by.

    A list-valued cell is sorted because `collect(DISTINCT …)` returns whatever order the engine
    produced (observed: `["s2","s1"]`); the rows themselves are sorted for the same reason. Values,
    keys and row counts are untouched, which is the part of the answer that matters.
    """
    normalized: list[str] = []
    for row in rows:
        ordered = {
            key: (sorted(value, key=str) if isinstance(value, list) else value)
            for key, value in sorted(row.items())
        }
        normalized.append(json_canonical(ordered))
    return sorted(normalized)


def _statement_differences(store: Path, rebuilt: Path) -> list[str]:
    """Compare every statement the demo runs, one at a time, and name the ones that disagree."""
    differences: list[str] = []
    for section in report.SECTIONS:
        for block in section.blocks:
            params = dict(block.params)
            committed_rows = queries.run(block.name, store, params)
            rebuilt_rows = queries.run(block.name, rebuilt, params)
            if normalize_rows(committed_rows) == normalize_rows(rebuilt_rows):
                continue
            differences.append(
                f"{block.name}: the answers differ "
                f"({len(committed_rows)} row(s) committed, {len(rebuilt_rows)} rebuilt)"
            )
    return differences


def _count_difference(committed: Mapping[str, int], rebuilt: Mapping[str, int]) -> list[str]:
    """Counts first: a graph that lost a node explains the statement that then answers less."""
    return [
        f"{name}: committed {committed.get(name)}, rebuilt {rebuilt.get(name)}"
        for name in ("nodes", "relationships")
        if committed.get(name) != rebuilt.get(name)
    ]


def verify_bundle(
    store: str | Path = STORE,
    *,
    traces: str | Path = TRACES,
    corpus: str | Path = CORPUS,
    policies: str | Path = POLICIES,
    binary: str | Path | None = None,
) -> Verification:
    """Rebuild the sources into a temp store and compare the answers with ``store``."""
    path = Path(store)
    if not path.exists():
        raise report.MissingStore(
            f"{path}: the committed bundle is missing; `python -m autopsy build` creates it. "
            f"verify does not create it, because a check that produced its own evidence would "
            f"pass by construction."
        )
    committed_counts = report.provenance(path, binary)
    statements = sum(len(section.blocks) for section in report.SECTIONS)

    with tempfile.TemporaryDirectory(prefix="autopsy-verify-") as scratch:
        rebuilt_path = Path(scratch) / "autopsy.rl"
        build_store(traces, corpus, policies, rebuilt_path, binary=binary)
        rebuilt_counts = counts(rebuilt_path, binary=binary)
        differences = _count_difference(committed_counts, rebuilt_counts)
        differences.extend(_statement_differences(path, rebuilt_path))

    return Verification(
        store=path,
        equal=not differences,
        committed_counts=committed_counts,
        rebuilt_counts=rebuilt_counts,
        differences=tuple(differences),
        statements=statements,
    )


def summary(result: Verification) -> str:
    """The one thing a reader needs: whether it matched, and what did not if it did not."""
    if result.equal:
        return (
            f"{result.store.as_posix()}: equal — {result.statements} statements, "
            f"{result.committed_counts['nodes']} nodes and "
            f"{result.committed_counts['relationships']} relationships agree with a rebuild "
            f"from the committed sources."
        )
    lines = [
        f"{result.store.as_posix()}: differs — the committed bundle is not what these sources "
        f"regenerate."
    ]
    lines.extend(f"  - {difference}" for difference in result.differences)
    return "\n".join(lines)
