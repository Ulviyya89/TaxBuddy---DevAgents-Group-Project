"""PgVectorStore against a real PostgreSQL + pgvector (CI starts one; skipped otherwise).

Locally: ``docker compose up -d --wait db``, then set ``TEST_POSTGRES_URL`` to the
``DATABASE_URL`` from ``.env.example`` and run ``./scripts/test tests/test_pgvector.py``.
"""

from __future__ import annotations

import os

import pytest

from app.rag.embeddings import HashingEmbedder
from app.rag.retriever import Retriever
from app.rag.store import InMemoryVectorStore, PgVectorStore

from .conftest import TAX_DOCS

URL = os.getenv("TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not URL, reason="set TEST_POSTGRES_URL to run against PostgreSQL")


def test_pgvector_ranks_like_the_in_memory_store():
    psycopg = pytest.importorskip("psycopg")
    from app.rag.documents import chunk_document

    embedder = HashingEmbedder()
    chunks = [c for d in TAX_DOCS for c in chunk_document(d)]
    vectors = embedder.embed([c.embedding_text for c in chunks])
    pg = PgVectorStore(lambda: psycopg.connect(URL), embedder.dimension, table="test_chunks")
    pg.reset_table()
    pg.add(chunks, vectors)
    memory = InMemoryVectorStore()
    memory.add(chunks, vectors)

    query = embedder.embed(["Who issues the T2202 certificate?"])[0]
    assert [m.chunk.id for m in pg.search(query, 3)] == [m.chunk.id for m in memory.search(query, 3)]
    result = Retriever(embedder, pg, min_score=0.2).retrieve("Who issues the T2202 certificate?")
    assert not result.no_match and result.matches[0].chunk.doc_id == "cra-t2202"
