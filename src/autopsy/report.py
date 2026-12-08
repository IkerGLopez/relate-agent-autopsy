"""The demo report: three sections, rendered from the committed bundle (`DESIGN.md` §7).

Why this is a module of its own: the report is the artefact a judge reads, and `PLAN.md` §3 M4
asks for it to be produced from **the committed store**, not from a build of the moment. Three
rules decide the shape of the code:

- **The statement is loaded, never copied.** Each block names a file in `queries/` and the text it
  prints is the text that ran, so the report, the catalogue and the tests cannot drift into three
  copies of the same Cypher (`DESIGN.md` §7, constitution §I).
- **The pinned engine reaches every read.** `render_report(binary=…)` forwards it to the header
  *and* to each statement: a report whose rows came from the default binary while its header named
  another would describe a store it did not read (review findings R1/R2/R3/R4 of the second pass).
- **One table of demo inputs, shared with `verify`.** `SECTIONS` carries the statements, their
  parameters and their columns; `autopsy.verify` reuses it to compare a rebuild with the bundle.
  Two lists of "what the demo asks" would be two things to keep in step, and the second one always
  loses.
- **Ordered and unordered cells are different formatters.** A path's `labels` and `edges` carry the
  order the traversal produced, so they are joined as they arrive; a `collect(DISTINCT …)` cell is a
  set on the engine side (`DESIGN.md` §3 Q2), so it is sorted before it is printed and the table
  stays diffable.

The three failure modes §7 names are three exceptions rather than one: a missing bundle, a store
that is not a bundle of the declared format, and a report that could not be written send a reader
to three different places. Collapsing them into "failed" would be the blurring constitution §VII
forbids.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO

from autopsy import __version__
from autopsy import queries
from autopsy.graph import EMBEDDING_DIM
from autopsy.store import info, run

#: Repository-relative, the way `build`'s defaults are: the command is documented to run from the
#: repository root, and a store elsewhere would be a different artefact with a different history.
STORE = Path("store") / "autopsy.rl"
TRACES = Path("traces")

#: The declared store contract. Verified on `relate` v1.3.0 against the committed bundle:
#: `{"layout":"bundle","superblock_version":1,"format_version":5,...}`. A store that answers
#: anything else is refused by name, because the header's "(bundle)" would otherwise be a claim the
#: file does not support.
EXPECTED_LAYOUT = "bundle"
EXPECTED_FORMAT_VERSION = 5

#: §7: "The `## Unverified` section is mandatory and its lines come from a fixed list in the code,
#: so a gap cannot disappear because someone tidied the output." Editing this list is a deliberate
#: act; a test pins its length so it cannot shrink silently.
UNVERIFIED: tuple[str, ...] = (
    "Principle V: the two recorded failure shapes only — `s3` retries a transient failure, "
    "`s4` and `s7` abort on a logic one; any other failure handling is unverified.",
    "Viewer: read-only over loopback; its Q1B panel's readability is not claimed.",
    "Retrieval quality: not measured on this corpus.",
    "Live path: three recorded runs against three providers (groq, openrouter, google) are "
    "committed beside the fixtures; any other provider, and the caps under real load, are "
    "unverified.",
)

_NO_ROWS = "_no rows_"
_ABSENT = "—"
_ARROW = " → "


class ReportError(RuntimeError):
    """The report cannot be produced; the message says which of the three causes it is."""


class MissingStore(ReportError):
    """The committed bundle is not there, so there is nothing to describe."""


class StoreMismatch(ReportError):
    """The path holds a store, but not a bundle of the format this report describes."""


class WriteFailure(ReportError):
    """The report was produced and could not be delivered to the stream."""


# --- cell formatters -------------------------------------------------------------------------
#
# Every column is one function of the row, not a key lookup: a cell that needs two fields (a
# witness and its marker) or a decision about order (sort a set, keep a path) would otherwise have
# to be decided in three places.


def _text(value: Any) -> str:
    """One value as the table shows it: an absent value is an em dash, never `None`."""
    return _ABSENT if value is None or value == "" else str(value)


def _number(value: Any) -> str:
    """A number with no thousands separator (§7), so the table stays diffable."""
    if value is None or value == "":
        return _ABSENT
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _join(values: Any, separator: str = ", ") -> str:
    """A list cell in the order it arrived — a path's order is part of what it means."""
    if not values:
        return _ABSENT
    return separator.join(str(value) for value in values)


def _join_set(values: Any) -> str:
    """A list cell that is a set on the engine side: sorted, so two runs render identically."""
    if not values:
        return _ABSENT
    return ", ".join(sorted(str(value) for value in values))


def _chunk(row: Mapping[str, Any]) -> str:
    return _text(row.get("chunk_id"))


def _document_path(row: Mapping[str, Any]) -> str:
    return _text(row.get("document_path"))


def _document_id(row: Mapping[str, Any]) -> str:
    return _text(row.get("document_id"))


def _witness(row: Mapping[str, Any]) -> str:
    witness = row.get("witness")
    marker = row.get("marker")
    if witness is None:
        return _ABSENT
    return _text(witness) if marker in (None, "") else f"{witness}: {marker}"


def _count(name: str) -> Callable[[Mapping[str, Any]], str]:
    """A count column: `chunk_count`, `session_count`, `influenced_decisions`."""

    def render(row: Mapping[str, Any]) -> str:
        return _number(row.get(name))

    return render


@dataclass(frozen=True)
class Column:
    """One table column: its heading, and how one row fills it."""

    label: str
    render: Callable[[Mapping[str, Any]], str]


@dataclass(frozen=True)
class Block:
    """One statement, and the table it produced.

    ``title`` is set when a section carries more than one statement (Query 1 asks two questions
    about the same decision), so the reader can tell the records from the path.
    """

    name: str
    params: Mapping[str, Any] = field(default_factory=dict)
    title: str | None = None
    caption: str | None = None
    columns: tuple[Column, ...] = ()
    reading: str = ""
    #: The fields whose value is a set on the engine side (`collect(DISTINCT …)`), declared once
    #: because two consumers need the same answer: the renderer sorts them for display, and
    #: `autopsy.verify` may sort exactly these and no others. A path's `chain` and `edges` are
    #: **not** here: their order is the traversal, and normalizing it away would report a
    #: reordered causal path as equal (review finding R3-001).
    unordered: tuple[str, ...] = ()


@dataclass(frozen=True)
class Section:
    """One `##` heading of the report and the statements printed under it."""

    heading: str
    blocks: tuple[Block, ...]


#: The fixed order of §7. The demo's inputs are part of the report's identity: `d1` is the refund
#: whose evidence Query 1 shows, `doc-poison` is the document Query 2 fans out from, and Query 3
#: takes no parameter because its question is about the whole store.
SECTIONS: tuple[Section, ...] = (
    Section(
        heading="## Query 1 — Why did this decision happen?",
        blocks=(
            Block(
                name="q1a_evidence",
                params={"decision_id": "d1"},
                title="### Q1A — evidence behind one decision",
                caption=(
                    "`decision d1 (refund)` — the chunks that were in context, "
                    "and where they came from."
                ),
                unordered=("read_in_sessions",),
                columns=(
                    Column("chunk", _chunk),
                    Column("document", _document_path),
                    Column("witness", _witness),
                    Column("sessions", lambda row: _join_set(row.get("read_in_sessions"))),
                ),
                reading=(
                    "the decision leaned on these chunks, and each one says where in the corpus it "
                    "came from."
                ),
            ),
            Block(
                name="q1b_chain",
                params={"decision_id": "d1"},
                title="### Q1B — the causal chain, as a path",
                caption=(
                    "The same support as one ordered path, from the session that read to the "
                    "decision it moved."
                ),
                columns=(
                    Column("hop", lambda row: _number(row.get("hops"))),
                    Column("labels", lambda row: _join(row.get("chain"), _ARROW)),
                    Column("edges", lambda row: _join(row.get("edges"), _ARROW)),
                ),
                reading=(
                    "the hops are the traversal itself, so the order here is the order the "
                    "evidence arrived in."
                ),
            ),
        ),
    ),
    Section(
        heading="## Query 2 — Which sessions share the poisoned document?",
        blocks=(
            Block(
                name="q2_fanout",
                params={"document_id": "doc-poison"},
                caption=(
                    "`document doc-poison` — every session that read it, "
                    "and what its chunks influenced."
                ),
                unordered=("sessions",),
                columns=(
                    Column("document", _document_id),
                    Column("path", _document_path),
                    Column("sessions", lambda row: _join_set(row.get("sessions"))),
                    Column("chunks", _count("chunk_count")),
                    Column("influenced decisions", _count("influenced_decisions")),
                ),
                reading=(
                    "cross-session reach that a span tree cannot show: one document, more than one "
                    "session."
                ),
            ),
        ),
    ),
    Section(
        heading="## Query 3 — Which decisions have no valid policy?",
        blocks=(
            Block(
                name="q3_uncovered",
                caption=(
                    "Every decision whose effect no active policy reaches or covers "
                    "(`DESIGN.md` §2.4)."
                ),
                unordered=("policy_ids",),
                columns=(
                    Column("decision", lambda row: _text(row.get("decision_id"))),
                    Column("action", lambda row: _text(row.get("action"))),
                    Column("effect", lambda row: _text(row.get("effect_kind"))),
                    Column("amount", lambda row: _number(row.get("effect_amount"))),
                    Column("policy", lambda row: _join_set(row.get("policy_ids"))),
                    Column("verdict", lambda row: _text(row.get("verdict"))),
                ),
                reading=(
                    "each row is an effect nothing authorized or something authorized and overrun, "
                    "and the verdict says which."
                ),
            ),
        ),
    ),
)


# --- rendering -------------------------------------------------------------------------------


def _cell(value: str) -> str:
    """One table cell: a pipe inside a value would end the cell and break the table."""
    return value.replace("|", "\\|")


def render_table(columns: Sequence[Column], rows: Sequence[Mapping[str, Any]]) -> str:
    """Render one Markdown table, or the `_no rows_` line that says the answer was empty."""
    if not rows:
        return _NO_ROWS
    lines = [
        "| " + " | ".join(column.label for column in columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for row in rows:
        rendered = " | ".join(_cell(column.render(row)) for column in columns)
        lines.append(f"| {rendered} |")
    return "\n".join(lines)


def render_block(block: Block, rows: Sequence[Mapping[str, Any]]) -> str:
    """One statement as it is printed: title, caption, table, the Cypher, and what it reads."""
    parts: list[str] = []
    if block.title:
        parts.append(block.title)
    if block.caption:
        parts.append(block.caption)
    parts.append(render_table(block.columns, rows))
    parts.append(f"```cypher\n{queries.load(block.name)}\n```")
    if block.reading:
        parts.append(f"Reading: {block.reading}")
    return "\n\n".join(parts)


def render_section(section: Section, rows: Mapping[str, Sequence[Mapping[str, Any]]]) -> str:
    """One section: its heading and every block it carries, in the fixed order."""
    parts = [section.heading]
    for block in section.blocks:
        parts.append(render_block(block, rows.get(block.name, ())))
    return "\n\n".join(parts)


def render_unverified() -> str:
    """The mandatory closing section, from the fixed list above."""
    return "\n\n".join(["## Unverified", "\n".join(f"- {line}" for line in UNVERIFIED)])


# --- provenance ------------------------------------------------------------------------------


def bundle_sha256(path: str | Path) -> str:
    """The hash of the bundle's bytes: what §7 means by provenance "not from running anything"."""
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError as error:
        raise MissingStore(f"{path}: the bundle could not be read: {error}") from error


def relate_version(binary: str | Path | None = None) -> str:
    """The CLI's own version, from ``relate --version`` (observed: ``Relate v1.3.0`` on line 1)."""
    output = run(["--version"], binary=binary)
    first = output.stdout.strip().splitlines()[0] if output.stdout.strip() else ""
    if not first.startswith("Relate "):
        raise ReportError(
            f"`relate --version` printed {first!r}, which is not the `Relate vX.Y.Z` line this "
            f"report reads."
        )
    return first.removeprefix("Relate ").strip()


def provenance(path: Path, binary: str | Path | None) -> dict[str, Any]:
    """One ``relate info`` call, validated once: layout, format and counts a header can quote."""
    details = info(path, binary=binary)
    layout = details.get("layout")
    version = details.get("format_version")
    if layout != EXPECTED_LAYOUT or version != EXPECTED_FORMAT_VERSION:
        raise StoreMismatch(
            f"{path}: `relate info` reports layout {layout!r} of format {version!r}, but this "
            f"report describes a {EXPECTED_LAYOUT} of format {EXPECTED_FORMAT_VERSION}. "
            f"Rebuild it with `python -m autopsy build`."
        )
    counted: dict[str, int] = {}
    for field_name, name in (("node_count", "nodes"), ("rel_count", "relationships")):
        value = details.get(field_name)
        if not isinstance(value, int) or isinstance(value, bool):
            raise ReportError(
                f"{path}: `relate info` reported no integer {field_name!r}: {str(details)[:200]}"
            )
        counted[name] = value
    return counted


def _trace_files(traces: str | Path) -> list[Path]:
    """The committed traces, sorted, so the header's list is stable."""
    directory = Path(traces)
    files = sorted(directory.glob("*.json"))
    if not files:
        raise ReportError(
            f"{directory}: no committed trace; the report names the sessions that produced the "
            f"store, so it will not guess them."
        )
    return files


def declared_retrieval(traces: str | Path) -> tuple[tuple[str, int], ...]:
    """Every strategy and ``k`` the committed traces declare (§6.4), never a renderer constant.

    More than one set is legitimate: the curated fixtures declare the store's hybrid retrieval while
    ``record`` declares lexical only (S23 — it keeps no query-side projection, so a query vector
    would have to be invented). Picking one session's parameters would describe a store built from
    the others, so every declared set is returned, sorted, and the header names them all. Reading
    them here is what makes a change to either side fail a test instead of silently leaving a report
    that claims what the build does not do.
    """
    pairs: set[tuple[str, int]] = set()
    for trace in _trace_files(traces):
        try:
            document = json.loads(trace.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ReportError(f"{trace}: the trace could not be read: {error}") from error
        for step in document.get("steps", ()):
            if step.get("step_type") == "retrieve":
                pairs.add((str(step.get("strategy")), int(step.get("k"))))
    if not pairs:
        raise ReportError(
            f"{traces}: the committed traces declare no retrieval parameters; the report names what"
            f" the sessions state, so it will not print a header it cannot source."
        )
    return tuple(sorted(pairs))


def render_header(
    store: str | Path,
    *,
    traces: str | Path = TRACES,
    binary: str | Path | None = None,
) -> str:
    """The provenance block: what was opened, hashed, counted and with which versions."""
    path = Path(store)
    counted = provenance(path, binary)
    committed = _trace_files(traces)
    retrieval = " · ".join(
        f"{strategy} · k={k}" for strategy, k in declared_retrieval(traces)
    )
    lines = [
        "# Agent Autopsy — demo report",
        "",
        f"- store: `{path.as_posix()}` ({EXPECTED_LAYOUT})",
        (
            f"- store sha256: `{bundle_sha256(path)}` — "
            f"nodes {counted['nodes']}, relationships {counted['relationships']}"
        ),
        f"- relate: {relate_version(binary)} · generated by autopsy {__version__}",
        "- sessions: "
        + ", ".join(f"`{Path(traces).as_posix()}/{trace.name}`" for trace in committed),
        f"- retrieval: {retrieval} · svd={EMBEDDING_DIM}",
    ]
    return "\n".join(lines)


def render_report(
    store: str | Path = STORE,
    *,
    traces: str | Path = TRACES,
    binary: str | Path | None = None,
) -> str:
    """The whole report: provenance, the three sections in order, and the declared gaps.

    The bundle is opened read-only and every statement is sequential: the store takes an exclusive
    lock, so two ``relate`` processes against one bundle answer ``storage locked``, not two
    answers.
    """
    path = Path(store)
    if not path.exists():
        raise MissingStore(
            f"{path}: the committed bundle is missing; `python -m autopsy build` creates it."
        )
    rows: dict[str, list[dict[str, Any]]] = {}
    for section in SECTIONS:
        for block in section.blocks:
            rows[block.name] = queries.run(
                block.name, path, dict(block.params), binary=binary
            )
    parts = [render_header(path, traces=traces, binary=binary)]
    for section in SECTIONS:
        parts.append(render_section(section, rows))
    parts.append(render_unverified())
    return "\n\n".join(parts) + "\n"


# --- delivery --------------------------------------------------------------------------------


def emit(text: str, stream: TextIO | None = None) -> None:
    """Write the finished report once, and translate a failed write into its own message.

    Rendered first, delivered second: a caller that reads a half-written report cannot tell it from
    a complete one, and §7 keeps the delivery failure separate from the two reasons a report cannot
    be produced at all.
    """
    target = sys.stdout if stream is None else stream
    try:
        target.write(text if text.endswith("\n") else text + "\n")
        target.flush()
    except (OSError, UnicodeError) as error:
        # `UnicodeError` is not an `OSError`: a stream whose encoding cannot carry the report's
        # arrows and em dashes raises from inside `write`, and it is the same failure — the report
        # was produced and could not be delivered. Letting it through would print a traceback
        # instead of the third message §7 declares (review finding R4-002).
        raise WriteFailure(f"could not write the report: {error}") from error
