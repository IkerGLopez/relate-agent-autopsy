"""The corpus chunking contract of `DESIGN.md` §6.1, and the demo corpus.

Why this exists in M1 rather than in the builder (M2): a trace asserts the
`text_sha256` of every chunk it references, and that digest is a digest of a
chunk boundary. If the boundary rule landed after the traces were curated, the
builder would reject three committed files and force a rewrite (PLAN §6 R10).

The rule is small on purpose: 400 characters per chunk with 80 of overlap,
documents read as UTF-8 and ordered by path, so two builds of the same corpus
are identical. Identity is declared, not inferred: a document's `doc_id` comes
from its front matter, because `DESIGN.md` §4.1 names the document `doc-poison`
while §7 gives its path as `corpus/refunds.md`, and a filename cannot be both.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from autopsy import paths

#: §6.1: characters per chunk and characters shared with the next one. Both are
#: named constants because the trace digests depend on them.
CHUNK_CHARS = 400
CHUNK_OVERLAP = 80
_CHUNK_STEP = CHUNK_CHARS - CHUNK_OVERLAP

FRONT_MATTER_FENCE = "---"
FRONT_MATTER_KEYS = frozenset({"doc_id", "title", "path"})
DOC_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class CorpusError(ValueError):
    """A corpus document is missing, malformed, or duplicated."""


@dataclass(frozen=True)
class Chunk:
    """One addressable piece of a document, with the digest a trace asserts."""

    chunk_id: str
    doc_id: str
    ordinal: int
    text: str
    text_sha256: str


@dataclass(frozen=True)
class Document:
    """One corpus file, already chunked.

    `content_hash` is the digest of the body — the text a session actually read
    — and it is the `Document` node's identity in `DESIGN.md` §1.2: the same
    corpus reached through two paths is one node. `size_bytes` is the file as it
    sits on disk, front matter included. `declared_path` is what the front matter
    says, and it is the value the store records; `path` is where the build
    actually found the file, which error messages and `declared_path`'s own check
    need (OW20).
    """

    doc_id: str
    path: Path
    declared_path: str
    title: str
    content_hash: str
    size_bytes: int
    chunks: tuple[Chunk, ...]


def text_sha256(text: str) -> str:
    """The digest form the traces record: ``sha256:<64 hex characters>``."""
    return "sha256:" + sha256(text.encode("utf-8")).hexdigest()


def chunk_text(body: str) -> tuple[str, ...]:
    """Split ``body`` into overlapping windows of :data:`CHUNK_CHARS`.

    The last window is short rather than padded: padding would change the text
    a digest covers, and the corpus is the single home of that text.
    """
    if not body:
        raise CorpusError("cannot chunk an empty text")
    windows: list[str] = []
    start = 0
    while start < len(body):
        windows.append(body[start : start + CHUNK_CHARS])
        if start + CHUNK_CHARS >= len(body):
            break
        start += _CHUNK_STEP
    return tuple(windows)


def parse_document(text: str, origin: str | Path = "<text>") -> tuple[dict[str, str], str]:
    """Split a corpus file into its declared front matter and its body.

    Front matter is required, not optional: an inferred id (`refunds` from the
    filename) would silently disagree with the id the traces and the design
    use, and the disagreement would surface only as a dangling chunk.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != FRONT_MATTER_FENCE:
        raise CorpusError(
            f"{origin}: missing front matter (expected a leading '{FRONT_MATTER_FENCE}' "
            f"block declaring doc_id and title)"
        )
    try:
        closing = next(
            position
            for position, line in enumerate(lines[1:], start=1)
            if line.strip() == FRONT_MATTER_FENCE
        )
    except StopIteration as exc:
        raise CorpusError(
            f"{origin}: front matter is not closed by a second '{FRONT_MATTER_FENCE}' line"
        ) from exc

    declared: dict[str, str] = {}
    for line in lines[1:closing]:
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        name = key.strip()
        if not separator:
            raise CorpusError(f"{origin}: front matter line {line!r} is not 'key: value'")
        if name not in FRONT_MATTER_KEYS:
            raise CorpusError(
                f"{origin}: unknown front matter key {name!r} "
                f"(known: {', '.join(sorted(FRONT_MATTER_KEYS))})"
            )
        if name in declared:
            raise CorpusError(f"{origin}: duplicate front matter key {name!r}")
        declared[name] = value.strip()

    for required in ("doc_id", "title", "path"):
        if not declared.get(required):
            raise CorpusError(f"{origin}: front matter is missing {required!r}")
    if not DOC_ID_PATTERN.match(declared["doc_id"]):
        raise CorpusError(
            f"{origin}: doc_id {declared['doc_id']!r} does not match {DOC_ID_PATTERN.pattern}"
        )
    # Where the document says it lives (OW20). The path is validated against the file the build
    # reached, in `load_document`: this half only refuses a spelling no tree could satisfy.
    problem = paths.shape_problem(declared["path"])
    if problem is not None:
        raise CorpusError(f"{origin}: front matter path {declared['path']!r} {problem}")

    body = "\n".join(lines[closing + 1 :]).strip("\n")
    if not body:
        raise CorpusError(f"{origin}: the document has no body after its front matter")
    return declared, body


def load_document(path: str | Path) -> Document:
    """Read, parse and chunk one corpus file."""
    document_path = Path(path)
    try:
        text = document_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CorpusError(f"{document_path}: cannot read the file: {exc}") from exc

    declared, body = parse_document(text, document_path)
    problem = paths.match_problem(declared["path"], document_path)
    if problem is not None:
        raise CorpusError(f"{document_path}: front matter path {problem}")
    doc_id = declared["doc_id"]
    windows = chunk_text(body)
    chunks = tuple(
        Chunk(
            chunk_id=f"{doc_id}#{ordinal}",
            doc_id=doc_id,
            ordinal=ordinal,
            text=window,
            text_sha256=text_sha256(window),
        )
        for ordinal, window in enumerate(windows)
    )
    return Document(
        doc_id=doc_id,
        path=document_path,
        declared_path=declared["path"],
        title=declared["title"],
        content_hash=text_sha256(body),
        size_bytes=len(text.encode("utf-8")),
        chunks=chunks,
    )


def load_corpus(root: str | Path) -> tuple[Document, ...]:
    """Load every ``*.md`` under ``root``, ordered by path.

    Path order is part of the contract: it is what makes two builds of the same
    corpus produce the same store (PLAN §6 R2).
    """
    corpus_root = Path(root)
    if not corpus_root.is_dir():
        raise CorpusError(f"{corpus_root}: the corpus directory does not exist")
    paths = sorted(corpus_root.glob("*.md"))
    if not paths:
        raise CorpusError(f"{corpus_root}: no corpus documents (*.md) found")

    documents = [load_document(path) for path in paths]
    seen: dict[str, Path] = {}
    for document in documents:
        first = seen.setdefault(document.doc_id, document.path)
        if first != document.path:
            raise CorpusError(
                f"{corpus_root}: duplicate doc_id {document.doc_id!r} "
                f"in {first.name} and {document.path.name}"
            )
    return tuple(documents)


def chunk_index(documents: tuple[Document, ...]) -> dict[str, Chunk]:
    """Index every chunk of every document by its ``chunk_id``."""
    return {
        chunk.chunk_id: chunk for document in documents for chunk in document.chunks
    }
