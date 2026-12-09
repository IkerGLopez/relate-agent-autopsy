"""The three demonstration queries, loaded from the text in ``queries/``.

`q0_ids` travels with them because it is the same kind of artefact — a statement, bound and never
interpolated — but it answers no question of its own: it returns the ids the bundle actually holds,
so the viewer can offer a parameter as a choice instead of asking a reader to guess an identifier
(`DESIGN.md` §5).

`DESIGN.md` §3 states each statement, and `queries/` is their single home: the
file on disk is what runs, so the design text, the test and M4's report cannot
drift into three copies of the same Cypher. This module only loads, binds and
executes — it sorts nothing and formats nothing, because the engine's
``collect(DISTINCT ...)`` order is not a contract and rendering order is the
report's business (`DESIGN.md` §3 Q2).

Parameters are always bound (`autopsy.store` renders ``--param NAME=JSON``), so a
statement here is a file with ``$names`` in it rather than a template.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from autopsy.store import query

#: Where the statements live: repository-relative, beside `corpus/` and `traces/`.
#: A member of the repository, not of the installed package, so a missing
#: directory is an error rather than an empty result.
QUERY_DIR = Path(__file__).resolve().parents[2] / "queries"

#: The parameters each statement binds, exactly as `DESIGN.md` §3 names them.
#: Declared here so a caller cannot misspell one into silence: an unbound
#: parameter is an empty match, not a failure, on the engine side.
REQUIRED_PARAMS: Mapping[str, tuple[str, ...]] = {
    # The picker names the ids the four statements below bind, so a parameter can be chosen from
    # what the store holds rather than typed from memory (`DESIGN.md` §5). It takes none: it asks
    # the same question of every call.
    "q0_ids": (),
    "q1a_evidence": ("decision_id",),
    "q1b_chain": ("decision_id",),
    "q2_fanout": ("document_id",),
    "q3_uncovered": (),
}


class QueryError(RuntimeError):
    """A statement file is missing, or its parameters do not match the catalogue."""


def load(name: str) -> str:
    """Return one committed statement, verbatim."""
    if name not in REQUIRED_PARAMS:
        raise QueryError(f"{name!r}: no such query; the catalogue is {sorted(REQUIRED_PARAMS)}")
    path = QUERY_DIR / f"{name}.cypher"
    if not path.is_file():
        raise QueryError(f"{path}: the statement is missing; queries/ belongs to the repository")
    return path.read_text(encoding="utf-8").strip()


def run(
    name: str,
    store: str | Path,
    params: Mapping[str, Any] | None = None,
    *,
    binary: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Execute one committed statement against ``store`` and return its rows.

    ``binary`` is forwarded to the seam so a caller that pinned one engine uses it here too: a
    check that reads the store through the default binary while reporting on a pinned one is
    checking something other than what it says (review finding R4-BINARY-IGNORED).
    """
    statement = load(name)
    given = dict(params or {})
    required = REQUIRED_PARAMS[name]
    missing = [parameter for parameter in required if parameter not in given]
    if missing:
        raise QueryError(f"{name}: missing parameter(s) {', '.join(missing)}")
    unexpected = sorted(set(given) - set(required))
    if unexpected:
        raise QueryError(f"{name}: takes no parameter(s) {', '.join(unexpected)}")
    return query(store, statement, params=given, binary=binary)


def evidence(store: str | Path, decision_id: str) -> list[dict[str, Any]]:
    """Q1A: the chunks that influenced one decision, with where they came from."""
    return run("q1a_evidence", store, {"decision_id": decision_id})


def chain(store: str | Path, decision_id: str) -> list[dict[str, Any]]:
    """Q1B: the same evidence as one ordered path from the session to the decision."""
    return run("q1b_chain", store, {"decision_id": decision_id})


def fan_out(store: str | Path, document_id: str) -> list[dict[str, Any]]:
    """Q2: every session that read a document, and what its chunks influenced (§III)."""
    return run("q2_fanout", store, {"document_id": document_id})


def uncovered(store: str | Path) -> list[dict[str, Any]]:
    """Q3: every decision whose policy is absent or does not reach it (`DESIGN.md` §2.4)."""
    return run("q3_uncovered", store)
