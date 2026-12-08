"""Semantic retrieval over official tax documents, with the no-match rule."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from .documents import Document, chunk_document
from .embeddings import Embedder
from .store import InMemoryVectorStore, ScoredChunk, VectorStore

DEFAULT_TOP_K = 4
CANDIDATES = 20  # dense candidates considered by the keyword rerank
CODE_BONUS = 0.15  # added to the ranking score when every code in the query matches


_CALENDAR_YEAR = re.compile(r"^(?:19|20)\d{2}$")


def codes_in(text: str) -> set[str]:
    """Tokens containing a digit — form, box and line numbers such as t2202, 14, 10100.

    Dense embeddings barely distinguish "box 14" from "box 34"; these tokens must match
    exactly, so the rerank rewards passages that contain them. Bare calendar years
    (e.g. 2026) are ignored so year mentions don't skew rankings away from timeless pages.
    """
    return {t for t in re.findall(r"[a-z]*\d[a-z\d]*", text.casefold()) if not _CALENDAR_YEAR.match(t)}


@dataclass(frozen=True)
class RetrievalResult:
    query: str
    matches: list[ScoredChunk]  # only chunks at or above the threshold
    best_score: float
    threshold: float

    @property
    def no_match(self) -> bool:
        """True when no passage is similar enough to support an answer."""
        return not self.matches


class Retriever:
    """Embed a question, find the closest chunks, and drop those below ``min_score``.

    ``min_score`` depends on the embedder; calibrate it with
    ``python -m app.evaluation.run_agent_eval --retrieval-only``.
    """

    def __init__(self, embedder: Embedder, store: VectorStore, min_score: float, top_k: int = DEFAULT_TOP_K):
        self.embedder, self.store = embedder, store
        self.min_score, self.top_k = min_score, top_k

    @classmethod
    def from_documents(
        cls, documents: list[Document], embedder: Embedder, min_score: float, top_k: int = DEFAULT_TOP_K
    ) -> Retriever:
        """Chunk and embed ``documents`` into a new in-memory store."""
        chunks = [chunk for doc in documents for chunk in chunk_document(doc)]
        store = InMemoryVectorStore()
        if chunks:
            store.add(chunks, embedder.embed([c.embedding_text for c in chunks]))
        return cls(embedder, store, min_score, top_k)

    def _rank_candidates(self, query: str, limit: int, also: Sequence[str] = ()) -> list[ScoredChunk]:
        queries = list(dict.fromkeys(q.strip() for q in (query, *also) if q.strip()))
        if not queries:
            return []
        best: dict[str, ScoredChunk] = {}
        for vector in self.embedder.embed(queries):
            for match in self.store.search(vector, limit):
                kept = best.get(match.chunk.id)
                if kept is None or match.score > kept.score:
                    best[match.chunk.id] = match
        codes = set().union(*(codes_in(q) for q in queries))

        def rank(match: ScoredChunk) -> float:
            if not codes:
                return match.score
            found = codes & codes_in(match.chunk.embedding_text)
            return match.score + CODE_BONUS * len(found) / len(codes)

        return sorted(best.values(), key=rank, reverse=True)

    def search(self, query: str, k: int | None = None, also: Sequence[str] = ()) -> list[ScoredChunk]:
        """Top-k chunks, without applying the threshold (multi-query, hybrid ranking).

        Each of ``query`` and the ``also`` wordings (e.g. the user's original question
        next to the agent's rewrite) fetches its closest ``CANDIDATES`` chunks by
        embedding; a chunk found by several keeps its best cosine similarity. Chunks are
        then ranked by that similarity plus ``CODE_BONUS`` times the share of the
        queries' codes (see :func:`codes_in`) found in the chunk. The returned ``score``
        stays the cosine similarity, so the no-match threshold keeps its calibrated meaning.
        """
        top_k = k or self.top_k
        return self._rank_candidates(query, max(CANDIDATES, top_k), also=also)[:top_k]

    def retrieve(self, query: str, also: Sequence[str] = ()) -> RetrievalResult:
        """Top-k chunks that pass the threshold; empty ``matches`` means no match."""
        # Filter by min_score before truncating to top_k so a code-boosted sub-threshold
        # chunk can't evict an above-threshold match.
        ranked = self._rank_candidates(query, max(CANDIDATES, self.top_k), also=also)
        above = [m for m in ranked if m.score >= self.min_score]
        return RetrievalResult(
            query=query,
            matches=above[: self.top_k],
            best_score=max((m.score for m in ranked), default=0.0),
            threshold=self.min_score,
        )
