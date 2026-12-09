"""Text embedders. Every embedder returns L2-normalized vectors, so a dot product is
cosine similarity."""

from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from typing import Protocol

import numpy as np

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class Embedder(Protocol):
    dimension: int
    name: str

    def embed(self, texts: list[str]) -> np.ndarray:
        """Return an array of shape (len(texts), dimension) with unit-length rows."""
        ...


@lru_cache(maxsize=2)
def load_sentence_model(model_name: str = DEFAULT_MODEL):
    """Load a Sentence Transformers model once per process; the tax retriever and the
    category classifier share it. Downloads about 90 MB on first use.

    Raises:
        OSError: the model isn't cached and can't be downloaded.
    """
    from sentence_transformers import SentenceTransformer  # heavy import, deferred

    return SentenceTransformer(model_name)


def _normalize(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(norms == 0, 1, norms)


class SentenceTransformerEmbedder:
    """The production embedder (Sentence Transformers, 384 dimensions by default).

    The model downloads on first use (about 90 MB) and needs the
    ``sentence-transformers`` package, which pulls in PyTorch.
    """

    def __init__(self, model_name: str = DEFAULT_MODEL):
        self._model = load_sentence_model(model_name)
        self.name = model_name
        # sentence-transformers 6 renamed the method; keep both so either version works.
        get_dimension = getattr(self._model, "get_embedding_dimension", None) or (
            self._model.get_sentence_embedding_dimension
        )
        self.dimension = int(get_dimension())

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors = self._model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
        return np.asarray(vectors, dtype=np.float32)


class HashingEmbedder:
    """A dependency-free bag-of-words embedder for tests and offline runs.

    Words are hashed into ``dimension`` buckets. It matches shared words only (no
    synonyms), so retrieval quality is lower than the Sentence Transformers model;
    scores from the two are not comparable, and each needs its own no-match threshold.
    """

    def __init__(self, dimension: int = 1024):
        self.dimension = dimension
        self.name = f"hashing-{dimension}"

    def embed(self, texts: list[str]) -> np.ndarray:
        matrix = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for row, text in enumerate(texts):
            for token in re.findall(r"[a-z0-9]+", text.casefold()):
                if len(token) < 2:
                    continue
                bucket = int(hashlib.md5(token.encode()).hexdigest(), 16) % self.dimension
                matrix[row, bucket] += 1.0
        return _normalize(matrix)
