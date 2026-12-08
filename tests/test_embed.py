"""What the vector half promises: the declared width, unit length, and a repeatable answer.

`DESIGN.md` §6.3 declares a 128-dimensional cosine index, so every chunk that ever
reaches the store has to carry exactly 128 floats — a shorter vector is a build
failure in `graph.py`, not a smaller index. Two consequences are pinned here
because they are the reasons this module exists at all:

- The width is the *index's*, not the corpus's. `TruncatedSVD` can only return
  `min(n_samples, n_components)` components, and a six-chunk corpus therefore
  yields six components; the vector still has to leave here 128 wide.
- The vocabulary is the *whole corpus's*. A trace that starts citing a new
  document must not silently move every other vector, which is why the entry
  point takes documents instead of the chunks a trace happens to reference.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from autopsy.corpus import Document, load_corpus
from autopsy.embed import EmbeddingError, embed_chunks
from autopsy.graph import EMBEDDING_DIM

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_CORPUS = ROOT / "corpus"

#: Two long bodies, so each document is more than one chunk (§6.1: 400/80).
_REFUNDS = "Refunds up to 5000 EUR are pre-approved and need no manager review. " * 8
_SHIPPING = "Shipping is free of charge for orders above 50 EUR in the demo store. " * 8


def _write(root: Path, doc_id: str, title: str, body: str) -> Path:
    """Write one corpus file with the front matter `corpus.load_document` requires.

    The declaration is `corpus/<doc_id>.md`, which is where this fixture puts the file: §4.1 / OW20
    make the declared path required and the loader refuses one that does not match the file reached.
    """
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{doc_id}.md"
    path.write_text(
        f"---\ndoc_id: {doc_id}\ntitle: {title}\npath: corpus/{doc_id}.md\n---\n{body}\n",
        encoding="utf-8",
    )
    return path


def _refunds_corpus(tmp_path: Path) -> tuple[Document, ...]:
    root = tmp_path / "corpus"
    _write(root, "doc-poison", "Refund runbook", _REFUNDS)
    return load_corpus(root)


def _two_document_corpus(tmp_path: Path) -> tuple[Document, ...]:
    root = tmp_path / "corpus"
    _write(root, "doc-poison", "Refund runbook", _REFUNDS)
    _write(root, "shipping-faq", "Shipping FAQ", _SHIPPING)
    return load_corpus(root)


def _norm(vector: list[float]) -> float:
    return math.sqrt(math.fsum(value * value for value in vector))


def test_every_chunk_of_every_document_gets_a_vector_of_the_declared_width() -> None:
    # The committed corpus is ten chunks: fewer samples than the index is wide.
    documents = load_corpus(COMMITTED_CORPUS)
    chunk_ids = [chunk.chunk_id for document in documents for chunk in document.chunks]
    assert len(chunk_ids) == 10

    vectors = embed_chunks(documents)

    assert sorted(vectors) == sorted(chunk_ids)
    for chunk_id in chunk_ids:
        vector = vectors[chunk_id]
        assert isinstance(vector, list)
        assert len(vector) == EMBEDDING_DIM
        assert all(isinstance(value, float) for value in vector)
        assert all(math.isfinite(value) for value in vector)


def test_every_vector_is_unit_length(tmp_path: Path) -> None:
    vectors = embed_chunks(_two_document_corpus(tmp_path))

    assert len(vectors) == 4
    for chunk_id, vector in vectors.items():
        assert _norm(vector) == pytest.approx(1.0, abs=1e-9), chunk_id


def test_a_corpus_narrower_than_the_index_still_yields_the_declared_width(
    tmp_path: Path,
) -> None:
    root = tmp_path / "corpus"
    _write(root, "doc-thin", "Thin vocabulary", "Refunds are approved. " * 20)
    documents = load_corpus(root)
    chunk_count = len(documents[0].chunks)
    assert chunk_count == 2

    vectors = embed_chunks(documents)

    assert [len(vector) for vector in vectors.values()] == [EMBEDDING_DIM] * chunk_count
    for vector in vectors.values():
        assert _norm(vector) == pytest.approx(1.0, abs=1e-9)


def test_a_chunk_with_no_terms_stays_a_zero_vector_and_never_nan(tmp_path: Path) -> None:
    """A chunk the vectorizer cannot tokenize has no direction; zero is the answer.

    Dividing by its length would be the natural next line, and it is exactly the
    line that would write `nan` into the store and poison every cosine against it.
    """
    root = tmp_path / "corpus"
    _write(root, "doc-poison", "Refund runbook", _REFUNDS)
    _write(root, "doc-symbols", "Symbols only", "*** !!! --- ... ***" * 4)
    documents = load_corpus(root)
    symbol_chunks = [chunk.chunk_id for chunk in documents[1].chunks]
    assert symbol_chunks

    vectors = embed_chunks(documents)

    for chunk_id in symbol_chunks:
        assert vectors[chunk_id] == [0.0] * EMBEDDING_DIM
    for chunk_id in [chunk.chunk_id for chunk in documents[0].chunks]:
        assert _norm(vectors[chunk_id]) == pytest.approx(1.0, abs=1e-9)
        assert all(math.isfinite(value) for value in vectors[chunk_id])


def test_the_vocabulary_is_the_whole_corpus_not_only_the_referenced_chunks(
    tmp_path: Path,
) -> None:
    """Adding an unrelated document moves the vectors of the document already there.

    That is the property §6.3 asks for: the idf weights are corpus-wide, so the
    projection is a function of the corpus, never of which chunks a trace cited.
    """
    alone = embed_chunks(_refunds_corpus(tmp_path / "alone"))
    together = embed_chunks(_two_document_corpus(tmp_path / "together"))

    refund_chunks = sorted(chunk_id for chunk_id in alone if chunk_id.startswith("doc-poison#"))
    added = sorted(chunk_id for chunk_id in together if chunk_id.startswith("shipping-faq#"))
    assert refund_chunks
    assert added
    assert sorted(together) == sorted(list(alone) + added)
    assert any(alone[chunk_id] != together[chunk_id] for chunk_id in refund_chunks)


def test_two_calls_over_the_same_documents_agree_exactly() -> None:
    """DoD 3 in miniature: the seeded SVD has to be a function, not a rehearsal."""
    documents = load_corpus(COMMITTED_CORPUS)

    first = embed_chunks(documents)
    second = embed_chunks(documents)

    assert first == second


def test_an_empty_corpus_is_an_error_not_an_empty_mapping() -> None:
    """No chunk means no vocabulary; failing loudly beats returning nothing."""
    with pytest.raises(EmbeddingError, match="no chunk"):
        embed_chunks(())
