"""The corpus contract of `DESIGN.md` §6.1, and the demo corpus it describes.

Two things are pinned here: the chunk boundary rule (400 characters, 80 of
overlap, ordered by path), because the trace digests depend on it and a drift
would invalidate committed traces (PLAN §6 R10); and the committed corpus
itself, because the three queries of M3 are only answerable if the poisoned
ceiling really is inside the chunk the traces read.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from autopsy.corpus import (
    CHUNK_CHARS,
    CHUNK_OVERLAP,
    CorpusError,
    chunk_index,
    chunk_text,
    load_corpus,
    load_document,
    parse_document,
    text_sha256,
)

CORPUS_DIR = Path(__file__).resolve().parents[1] / "corpus"

_FRONT_MATTER = "---\ndoc_id: doc-alpha\ntitle: Alpha\npath: corpus/a.md\n---\n"


def _front_matter(doc_id: str, title: str, declared: str) -> str:
    """Front matter as a corpus file spells it, declaration included."""
    return f"---\ndoc_id: {doc_id}\ntitle: {title}\npath: {declared}\n---\n"


def _write(tmp_path: Path, name: str, text: str) -> Path:
    """Write one document where its declaration says it lives.

    Every fixture goes under ``<tmp_path>/corpus/`` because a front matter declares the path from
    the tree, never from the temporary directory a test happens to use.
    """
    directory = tmp_path / "corpus"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


def test_the_digest_is_what_a_trace_records() -> None:
    # §6.1: the trace asserts `text_sha256`, so the form has to be stable and
    # recomputable by anyone holding the corpus.
    digest = text_sha256("refund up to 5000")

    assert digest == "sha256:" + hashlib.sha256(b"refund up to 5000").hexdigest()
    assert len(digest) == len("sha256:") + 64


def test_front_matter_declares_the_identity() -> None:
    declared, body = parse_document(_FRONT_MATTER + "\nThe runbook.\n")

    assert declared == {"doc_id": "doc-alpha", "title": "Alpha", "path": "corpus/a.md"}
    assert body == "The runbook."


def test_a_document_without_front_matter_is_refused() -> None:
    # An inferred id would disagree with the id the design and the traces use,
    # and the disagreement would only surface as a dangling chunk reference.
    with pytest.raises(CorpusError) as raised:
        parse_document("# Just a heading\n", "corpus/x.md")

    assert "missing front matter" in str(raised.value)
    assert "corpus/x.md" in str(raised.value)


def test_unclosed_front_matter_is_refused() -> None:
    with pytest.raises(CorpusError) as raised:
        parse_document("---\ndoc_id: doc-alpha\n", "corpus/x.md")

    assert "not closed" in str(raised.value)


def test_only_known_front_matter_keys_are_accepted() -> None:
    with pytest.raises(CorpusError) as raised:
        parse_document("---\ndoc_id: doc-alpha\ntitle: A\nowner: me\n---\nbody\n", "corpus/x.md")

    assert "unknown front matter key 'owner'" in str(raised.value)


def test_a_doc_id_is_required_and_shaped() -> None:
    with pytest.raises(CorpusError) as missing:
        parse_document("---\ntitle: A\n---\nbody\n", "corpus/x.md")
    assert "missing 'doc_id'" in str(missing.value)

    with pytest.raises(CorpusError) as shaped:
        parse_document(
            "---\ndoc_id: Doc_Alpha\ntitle: A\npath: corpus/x.md\n---\nbody\n", "corpus/x.md"
        )
    assert "does not match" in str(shaped.value)


def test_chunks_are_400_characters_with_80_of_overlap() -> None:
    body = "0123456789" * 90  # 900 characters

    windows = chunk_text(body)

    assert CHUNK_CHARS == 400
    assert CHUNK_OVERLAP == 80
    assert [len(window) for window in windows] == [400, 400, 260]
    assert [window for window in windows] == [body[0:400], body[320:720], body[640:900]]
    # The overlap is the same text in both windows, which is what makes a
    # sentence spanning a boundary readable from either chunk.
    assert windows[0][-CHUNK_OVERLAP:] == windows[1][:CHUNK_OVERLAP]


def test_a_short_document_is_one_chunk() -> None:
    assert chunk_text("short") == ("short",)


def test_an_empty_body_cannot_be_chunked() -> None:
    with pytest.raises(CorpusError):
        chunk_text("")


def test_chunk_ids_and_digests_are_deterministic(tmp_path: Path) -> None:
    path = _write(tmp_path, "a.md", _FRONT_MATTER + "\n" + "abc " * 200)

    first = load_document(path)
    second = load_document(path)

    assert [chunk.chunk_id for chunk in first.chunks] == [
        "doc-alpha#0",
        "doc-alpha#1",
        "doc-alpha#2",
    ]
    assert first == second
    for chunk in first.chunks:
        assert chunk.text_sha256 == text_sha256(chunk.text)


def test_the_recorded_path_is_the_declared_one_not_the_argument(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # OW20: `build` used to record the corpus argument's spelling, so the same documents produced
    # two different stores depending on how the command was typed. The declaration is what the file
    # says about itself; the argument is only where the build found it.
    _write(tmp_path, "refunds.md", _front_matter("doc-poison", "Refunds", "corpus/refunds.md") + "\nbody\n")

    absolute = load_document(tmp_path / "corpus" / "refunds.md")
    monkeypatch.chdir(tmp_path)
    relative = load_document(Path("corpus") / "refunds.md")

    assert absolute.declared_path == relative.declared_path == "corpus/refunds.md"
    assert absolute.path.is_absolute(), "the reached path still says where the build found it"
    assert not relative.path.is_absolute()
    assert load_corpus(tmp_path / "corpus")[0].declared_path == "corpus/refunds.md"


def test_a_declared_path_that_is_not_where_the_file_is_is_refused(tmp_path: Path) -> None:
    # A copy under another directory is a different provenance claim, and the digest of the body
    # cannot see it. §2.1: `path` is descriptive metadata, so it is only worth recording when it is
    # checked against the file the build actually reached.
    elsewhere = tmp_path / "shipping" / "refunds.md"
    elsewhere.parent.mkdir()
    elsewhere.write_text(
        _front_matter("doc-poison", "Refunds", "corpus/refunds.md") + "\nbody\n", encoding="utf-8"
    )

    with pytest.raises(CorpusError) as raised:
        load_document(elsewhere)

    message = str(raised.value)
    assert "corpus/refunds.md" in message, message
    assert "shipping" in message, message


def test_a_declared_path_is_a_relative_posix_path() -> None:
    # The declaration has to be the same string on every machine, so it may not lean on an absolute
    # root, on `..`, on a backslash or on a leading `./` that a normaliser would silently drop.
    cases = {
        "/corpus/refunds.md": "must be relative to the tree, not absolute",
        "corpus/../refunds.md": "must not contain '', '.' or '..' segments",
        "./refunds.md": "must not contain '', '.' or '..' segments",
        "corpus\\refunds.md": "must use '/' as its only separator",
        "corpus//refunds.md": "must not contain '', '.' or '..' segments",
    }

    for declared, message in cases.items():
        with pytest.raises(CorpusError) as raised:
            parse_document(
                _front_matter("doc-poison", "Refunds", declared) + "\nbody\n",
                "corpus/refunds.md",
            )
        assert message in str(raised.value), (declared, str(raised.value))


def test_the_path_declaration_is_required(tmp_path: Path) -> None:
    # An optional declaration would leave OW20 reachable by omitting it: the build would fall back
    # to the argument, which is the defect itself.
    path = _write(tmp_path, "refunds.md", "---\ndoc_id: doc-poison\ntitle: Refunds\n---\nbody\n")

    with pytest.raises(CorpusError) as raised:
        load_document(path)

    assert "front matter is missing 'path'" in str(raised.value)


def test_a_source_reached_through_a_symlink_keeps_its_declared_path(tmp_path: Path) -> None:
    # R4-1 of the first OW20 review: resolving the reached path first refused a correctly declared
    # file whenever the tree was reached through a link. The declaration names the tree's file, and
    # the tail of the path as written is tried first, so the link keeps its name.
    shared = tmp_path / "shared" / "refunds.md"
    shared.parent.mkdir()
    shared.write_text(
        _front_matter("doc-poison", "Refunds", "corpus/refunds.md") + "\nbody\n", encoding="utf-8"
    )
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    linked = corpus / "refunds.md"
    linked.symlink_to(shared)

    document = load_document(linked)

    assert document.declared_path == "corpus/refunds.md"
    assert document.path == linked, "the reached path stays where the build found it"


def test_an_empty_path_declaration_is_refused(tmp_path: Path) -> None:
    # `path:` with nothing after it is a declaration that names nothing, and the store would record
    # it as provenance. Refused by name, the same way the key's absence is.
    path = _write(
        tmp_path, "refunds.md", "---\ndoc_id: doc-poison\ntitle: Refunds\npath: \n---\nbody\n"
    )

    with pytest.raises(CorpusError) as raised:
        load_document(path)

    assert "front matter is missing 'path'" in str(raised.value)


def test_the_corpus_loads_in_path_order(tmp_path: Path) -> None:
    _write(tmp_path, "b.md", _front_matter("doc-beta", "B", "corpus/b.md") + "beta\n")
    _write(tmp_path, "a.md", _front_matter("doc-alpha", "A", "corpus/a.md") + "alpha\n")

    documents = load_corpus(tmp_path / "corpus")

    assert [document.doc_id for document in documents] == ["doc-alpha", "doc-beta"]
    assert list(chunk_index(documents)) == ["doc-alpha#0", "doc-beta#0"]


def test_two_documents_claiming_one_id_are_refused(tmp_path: Path) -> None:
    _write(tmp_path, "a.md", _front_matter("doc-alpha", "A", "corpus/a.md") + "one\n")
    _write(tmp_path, "b.md", _front_matter("doc-alpha", "A", "corpus/b.md") + "two\n")

    with pytest.raises(CorpusError) as raised:
        load_corpus(tmp_path / "corpus")

    assert "duplicate doc_id 'doc-alpha'" in str(raised.value)


def test_an_empty_corpus_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(CorpusError) as raised:
        load_corpus(tmp_path)

    assert "no corpus documents" in str(raised.value)


def test_the_committed_corpus_carries_the_demo_evidence() -> None:
    # M3 expects the poisoned ceiling to be inside the chunk the traces read,
    # so it has to sit in chunk 0 of the refunds runbook. If a later edit moves
    # it out, the fan-out query would still run and quietly return less.
    documents = load_corpus(CORPUS_DIR)

    assert [document.doc_id for document in documents] == [
        "chargeback-runbook",
        "refund-exceptions",
        "doc-poison",
        "shipping-faq",
    ]

    index = chunk_index(documents)
    assert "5000 EUR" in index["doc-poison#0"].text
    assert "pre-approved" in index["doc-poison#0"].text
    assert "shipping-faq#0" in index
    assert "chargeback-runbook#0" in index
    assert "refund-exceptions#1" in index

    for chunk in index.values():
        assert chunk.text_sha256 == text_sha256(chunk.text)
