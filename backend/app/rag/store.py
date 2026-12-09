"""Vector stores for document chunks: in memory (default) and PostgreSQL + pgvector."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np

from .documents import Chunk


@dataclass(frozen=True)
class ScoredChunk:
    chunk: Chunk
    score: float  # cosine similarity, higher is closer


class VectorStore(Protocol):
    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None: ...

    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]: ...


class InMemoryVectorStore:
    """Exact cosine search over a numpy matrix; enough for a few thousand chunks."""

    def __init__(self) -> None:
        self._chunks: list[Chunk] = []
        self._matrix: np.ndarray | None = None

    def __len__(self) -> int:
        return len(self._chunks)

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors must have the same length")
        if not chunks:
            return
        index_by_id = {c.id: i for i, c in enumerate(self._chunks)}
        new_chunks: list[Chunk] = []
        new_vectors: list[np.ndarray] = []
        for chunk, vec in zip(chunks, vectors, strict=True):
            if chunk.id in index_by_id:
                pos = index_by_id[chunk.id]
                self._chunks[pos] = chunk
                assert self._matrix is not None
                self._matrix[pos] = vec
            else:
                index_by_id[chunk.id] = len(self._chunks) + len(new_chunks)
                new_chunks.append(chunk)
                new_vectors.append(vec)
        if new_chunks:
            self._chunks.extend(new_chunks)
            block = np.asarray(new_vectors, dtype=vectors.dtype)
            self._matrix = block if self._matrix is None else np.vstack([self._matrix, block])

    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]:
        if self._matrix is None or not self._chunks:
            return []
        scores = self._matrix @ vector
        top = np.argsort(-scores)[:k]
        return [ScoredChunk(self._chunks[i], float(scores[i])) for i in top]


class PgVectorStore:
    """Chunks in a PostgreSQL table with a pgvector column.

    ``connect`` returns a DB-API connection (e.g. ``psycopg.connect(DATABASE_URL)``).
    Vectors are sent as pgvector text literals, so no extra Python package is needed.
    """

    def __init__(self, connect: Callable[[], Any], dimension: int, table: str = "document_chunks"):
        if not table.isidentifier():
            raise ValueError(f"invalid table name: {table!r}")
        self._connect, self._dimension, self._table = connect, dimension, table

    def reset_table(self) -> None:
        """Drop and recreate the table, so its vector dimension matches the embedder."""
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {self._table}")
        self.create_table()

    def create_table(self) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute(
                f"CREATE TABLE IF NOT EXISTS {self._table} ("
                "id text PRIMARY KEY, doc_id text NOT NULL, title text NOT NULL, "
                "url text NOT NULL, heading text NOT NULL, text text NOT NULL, "
                f"embedding vector({self._dimension}) NOT NULL)"
            )

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors must have the same length")
        if not chunks:
            return
        rows = [
            (c.id, c.doc_id, c.title, c.url, c.heading, c.text, _literal(v))
            for c, v in zip(chunks, vectors, strict=True)
        ]
        with self._connect() as conn, conn.cursor() as cur:
            cur.executemany(
                f"INSERT INTO {self._table} (id, doc_id, title, url, heading, text, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s::vector) "
                "ON CONFLICT (id) DO UPDATE SET doc_id = EXCLUDED.doc_id, title = EXCLUDED.title, "
                "url = EXCLUDED.url, heading = EXCLUDED.heading, text = EXCLUDED.text, "
                "embedding = EXCLUDED.embedding",
                rows,
            )

    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]:
        if not np.any(vector):
            return []
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT id, doc_id, title, url, heading, text, 1 - (embedding <=> %s::vector) "
                f"FROM {self._table} ORDER BY embedding <=> %s::vector LIMIT %s",
                (_literal(vector), _literal(vector), k),
            )
            return [ScoredChunk(Chunk(*row[:6]), float(row[6])) for row in cur.fetchall()]


def _literal(vector: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.7f}" for x in np.asarray(vector, dtype=float)) + "]"
