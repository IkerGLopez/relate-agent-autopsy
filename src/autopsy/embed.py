"""The vector half of retrieval (`DESIGN.md` §6.3), computed once, locally.

Why this is a module of its own: the projection has to be *one* fitted model over
*one* vocabulary. Fit it per session and two sessions reading the same chunk
would carry two different vectors for it, which breaks the single-node identity
`DESIGN.md` §III asks for; fit it over only the chunks a trace happened to cite
and adding a document to a later trace would move every earlier vector. So the
entry point takes the whole loaded corpus and the vocabulary is the corpus's.

Two arithmetic facts of `TruncatedSVD` decide the shape of this code:

- It refuses `n_components` above the number of vocabulary features, so the
  request is capped there. On a corpus with a real vocabulary the request is
  exactly :data:`~autopsy.graph.EMBEDDING_DIM`, as §6.3 states.
- It cannot return more components than the matrix has rank, so a six-chunk
  corpus yields six columns however many were requested. The declared dimension
  is the *index's* (128), not the corpus's, and every missing component is one
  the SVD found no variance for: padding with zeros keeps the vector's length
  and its cosine similarity intact, whereas a short vector would be rejected by
  the builder and break the vector index.

Nothing here is normalized "roughly": each row is divided by its own L2 norm, and
a row with no terms is left as the zero vector rather than divided by zero. A
`nan` in an embedding would poison every cosine computed against it, and the
store has no way to say "this vector was a mistake".
"""

from __future__ import annotations

import math
from typing import Sequence

from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from autopsy.corpus import Document
from autopsy.graph import EMBEDDING_DIM

#: §6.3 and §6.5: the seed is part of the contract, not a tuning knob. Two builds
#: of the same corpus must agree, so the basis must not wander between them.
SVD_SEED = 1729


class EmbeddingError(ValueError):
    """The corpus cannot be projected into the declared vector space."""


def _chunk_ids_and_texts(documents: Sequence[Document]) -> tuple[list[str], list[str]]:
    """Every chunk of every document, in the corpus order `load_corpus` fixed."""
    chunk_ids: list[str] = []
    texts: list[str] = []
    for document in documents:
        for chunk in document.chunks:
            chunk_ids.append(chunk.chunk_id)
            texts.append(chunk.text)
    return chunk_ids, texts


def _unit(vector: Sequence[float]) -> list[float]:
    """One row as 128 L2-normalized floats; an all-zero row stays all zeros."""
    values = [float(value) for value in vector]
    values += [0.0] * (EMBEDDING_DIM - len(values))
    norm = math.sqrt(math.fsum(value * value for value in values))
    if norm == 0.0:
        return [0.0] * EMBEDDING_DIM
    return [value / norm for value in values]


def embed_chunks(documents: Sequence[Document]) -> dict[str, list[float]]:
    """Project every chunk of ``documents`` into the 128-dimensional index space.

    The result is keyed by ``chunk_id`` so a builder can attach a vector to the
    chunk node it already has, and it covers chunks no trace referenced: their
    vectors are what makes a later citation a different graph rather than a
    different vocabulary.
    """
    chunk_ids, texts = _chunk_ids_and_texts(documents)
    if not chunk_ids:
        raise EmbeddingError(
            "cannot embed a corpus with no chunk: the TF-IDF vocabulary would be empty"
        )

    matrix = TfidfVectorizer().fit_transform(texts)
    svd = TruncatedSVD(
        n_components=min(EMBEDDING_DIM, matrix.shape[1]),
        algorithm="randomized",
        random_state=SVD_SEED,
    )
    reduced = svd.fit_transform(matrix)
    return {
        chunk_id: _unit(row)
        for chunk_id, row in zip(chunk_ids, reduced, strict=True)
    }
