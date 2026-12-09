"""
🔎 TAXBUDDY — Semantic Tax Document Retrieval

This module helps Buddy find relevant information from official tax documents.

Instead of searching for exact words only, it uses semantic similarity
to understand what the user is asking and retrieve relevant passages.

It also checks important tax codes, form numbers, box numbers and line
numbers to improve the accuracy of search results.

Most importantly: if no relevant document is found, Buddy should not
make up an answer. That's our no-match rule! 🛡️
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from .documents import Document, chunk_document
from .embeddings import Embedder
from .store import InMemoryVectorStore, ScoredChunk, VectorStore

# ⚙️ DEFAULT SETTINGS
# These values control how many document passages are retrieved and ranked.

DEFAULT_TOP_K = 4

# Consider up to 20 candidates before applying keyword-based reranking.
CANDIDATES = 20

# Give a small ranking bonus when all requested tax codes are matched.
CODE_BONUS = 0.15


# 📅 Regular expression for identifying calendar years.
# We ignore standalone years so they don't unnecessarily affect rankings.
_CALENDAR_YEAR = re.compile(r"^(?:19|20)\d{2}$")


def codes_in(text: str) -> set[str]:
    """
    🔢 Extract important codes and numbers from a question or document.

    Examples:
        T2202
        Box 14
        Line 10100

    Why do we need this?

    Semantic embeddings may consider two similar numbers to have similar
    meanings. However, tax form numbers must match exactly.

    This function extracts tokens containing digits so the ranking
    process can give additional importance to exact code matches.

    Standalone calendar years, such as 2026, are ignored.
    """

    return {t for t in re.findall(r"[a-z]*\d[a-z\d]*", text.casefold()) if not _CALENDAR_YEAR.match(t)}


# 📦 RETRIEVAL RESULT
# Stores the results returned after searching the tax documents.
@dataclass(frozen=True)
class RetrievalResult:
    query: str

    # Only document passages that meet the similarity threshold.
    matches: list[ScoredChunk]

    # Highest similarity score found during retrieval.
    best_score: float

    # Minimum score required for a passage to be accepted.
    threshold: float

    @property
    def no_match(self) -> bool:
        """
        🚫 Check whether a suitable document passage was found.

        If matches is empty, Buddy should not generate an answer
        based on unsupported tax information.
        """
        return not self.matches


# 🧠 SEMANTIC RETRIEVER
# Responsible for finding relevant passages from official tax documents.
class Retriever:
    """
    Converts questions into embeddings, searches the vector store,
    ranks relevant passages and removes results below the threshold.

    The min_score value depends on the embedding model being used.

    To calibrate it, run:

        python -m app.evaluation.run_agent_eval --retrieval-only
    """

    def __init__(self, embedder: Embedder, store: VectorStore, min_score: float, top_k: int = DEFAULT_TOP_K):
        # Keep the embedding model and document store available.
        self.embedder, self.store = embedder, store

        # Set the minimum similarity score and number of results.
        self.min_score, self.top_k = min_score, top_k

    @classmethod
    def from_documents(
        cls, documents: list[Document], embedder: Embedder, min_score: float, top_k: int = DEFAULT_TOP_K
    ) -> Retriever:
        """
        📚 Prepare official tax documents for semantic search.

        Steps:
        1. Split documents into smaller passages (chunks).
        2. Convert each passage into an embedding.
        3. Store the embeddings in an in-memory vector database.
        4. Return a ready-to-use Retriever.
        """

        # Break larger documents into smaller searchable sections.
        chunks = [chunk for doc in documents for chunk in chunk_document(doc)]

        # Create an empty vector store.
        store = InMemoryVectorStore()

        # Only add embeddings when there are document chunks available.
        if chunks:
            store.add(chunks, embedder.embed([c.embedding_text for c in chunks]))

        # 🎉 Return the configured retrieval system.
        return cls(embedder, store, min_score, top_k)

    def _rank_candidates(self, query: str, limit: int, also: Sequence[str] = ()) -> list[ScoredChunk]:
        """
        🏆 Find and rank the most relevant document passages.

        This method supports multiple versions of a question.

        For example:
        - The user's original question.
        - A rewritten version of the same question.

        It compares their embeddings, removes duplicate passages
        and gives extra ranking importance to matching tax codes.
        """

        # Combine the original question and alternative wordings.
        # Remove duplicates while keeping their original order.
        queries = list(dict.fromkeys(q.strip() for q in (query, *also) if q.strip()))

        # No question? Nothing to search for.
        if not queries:
            return []

        # Keep track of the best similarity score for each unique passage.
        best: dict[str, ScoredChunk] = {}

        # 🔍 Search the vector database using each question wording.
        for vector in self.embedder.embed(queries):
            for match in self.store.search(vector, limit):
                kept = best.get(match.chunk.id)

                # If this passage has a better score, keep the better result.
                if kept is None or match.score > kept.score:
                    best[match.chunk.id] = match

        # 🔢 Extract all tax codes and numbers from the questions.
        codes = set().union(*(codes_in(q) for q in queries))

        def rank(match: ScoredChunk) -> float:
            """
            Calculate an adjusted ranking score.

            A passage gets a bonus when it contains the tax codes
            mentioned in the user's question.

            This helps distinguish similar but different tax references.
            """

            # If the question contains no codes, use its normal similarity.
            if not codes:
                return match.score

            # Find which requested codes appear in this passage.
            found = codes & codes_in(match.chunk.embedding_text)

            # Add a proportional bonus for matching codes.
            return match.score + CODE_BONUS * len(found) / len(codes)

        # Sort passages from highest to lowest adjusted ranking score.
        return sorted(best.values(), key=rank, reverse=True)

    def search(self, query: str, k: int | None = None, also: Sequence[str] = ()) -> list[ScoredChunk]:
        """
        🔎 Search for the top-k most relevant document passages.

        This method does not apply the minimum similarity threshold.

        How it works:
        1. Search using the original question and alternative wordings.
        2. Retrieve the closest candidate passages.
        3. Remove duplicate passages.
        4. Apply the tax-code ranking bonus.
        5. Return the highest-ranked results.

        Note:
        The returned score remains the original cosine similarity.
        The adjusted ranking score is only used to sort the passages.
        This keeps the no-match threshold properly calibrated.
        """

        # Use the requested number of results or the default.
        top_k = k or self.top_k

        # Retrieve candidates and return only the highest-ranked passages.
        return self._rank_candidates(query, max(CANDIDATES, top_k), also=also)[:top_k]

    def retrieve(self, query: str, also: Sequence[str] = ()) -> RetrievalResult:
        """
        🛡️ Retrieve only passages that meet the minimum similarity threshold.

        This is the main method used when Buddy needs reliable
        supporting information before answering a tax question.

        Important:
        A passage must meet the minimum similarity score before
        it can be included in the final results.

        If no passage meets the threshold, the result is marked
        as no_match so Buddy knows not to invent an answer.
        """

        # First, retrieve and rank the candidate passages.
        ranked = self._rank_candidates(query, max(CANDIDATES, self.top_k), also=also)

        # 🚦 Keep only passages that meet our minimum score.
        #
        # We filter BEFORE limiting to top_k.
        # This prevents a code-boosted but below-threshold passage
        # from pushing out a valid passage.
        above = [m for m in ranked if m.score >= self.min_score]

        # 📊 Package the final retrieval results.
        return RetrievalResult(
            query=query,
            # Return only the accepted passages.
            matches=above[: self.top_k],
            # Record the highest original similarity score.
            best_score=max((m.score for m in ranked), default=0.0),
            # Keep the threshold used for this search.
            threshold=self.min_score,
        )
