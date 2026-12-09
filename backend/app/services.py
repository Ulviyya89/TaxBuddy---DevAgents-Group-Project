"""Build the shared services (transactions, classifier, retriever, agent) from settings.

* ``DATABASE_URL`` — see ``app.db.database``; transactions are read from it, one profile at a time.
* ``VECTOR_STORE`` — ``pgvector`` (default when the database is PostgreSQL) or ``memory``.
* ``EMBEDDER`` — ``sentence-transformers`` (default) or ``hashing`` (no download; tests).
* ``RETRIEVAL_MIN_SCORE`` — overrides the no-match threshold for the chosen embedder.
* ``LLM_BASE_URL``, ``LLM_MODEL``, ``LLM_API_KEY`` — see ``app.llm.client``.
* ``VISION_MODEL`` (+ optional ``VISION_*``) — turns on receipt scanning; see ``app.llm.client``.
* ``ROUTER_PROMPT`` — prompt version for tool choice (default ``router.v3``).
"""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from pathlib import Path

from fastapi import Depends

from app.agent.agent import Agent
from app.agent.tools import build_tools
from app.auth import current_profile
from app.db.database import database_url, get_engine, get_sessionmaker, is_postgres
from app.db.models import Profile
from app.db.source import DbTransactionSource
from app.finance import TransactionSource
from app.imports.csv_import import Categorizer, NoCategorizer
from app.llm.client import LLMClient, VisionClient, client_from_env, vision_client_from_env
from app.ml.classifier import CategoryClassifier
from app.rag.documents import chunk_document, load_documents
from app.rag.embeddings import Embedder, HashingEmbedder, SentenceTransformerEmbedder
from app.rag.retriever import Retriever
from app.rag.store import PgVectorStore

REPO_ROOT = Path(__file__).resolve().parents[2]
TAX_DOCS_DIR = REPO_ROOT / "data" / "tax_docs"

# No-match thresholds per embedder, chosen on evaluation/retrieval_calibration.json (not
# the agent test set) by run_agent_eval --retrieval-only on 2026-12-06: 0.489 classifies
# 15/16 calibration queries for Sentence Transformers. The hashing embedder can't separate
# in- from out-of-scope queries (11/16), so with it the tax_answer prompt's no-match rule
# does that work. Re-run the calibration whenever the corpus or embedder changes.
MIN_SCORES = {"sentence-transformers": 0.489, "hashing": 0.253}

log = logging.getLogger(__name__)


def make_embedder(kind: str) -> Embedder:
    if kind == "hashing":
        return HashingEmbedder()
    if kind == "sentence-transformers":
        return SentenceTransformerEmbedder()
    raise ValueError(f"EMBEDDER must be 'sentence-transformers' or 'hashing', not {kind!r}")


def make_retriever(kind: str | None = None, docs_dir: Path = TAX_DOCS_DIR) -> Retriever:
    """Index the saved official tax pages with the chosen embedder, in memory."""
    kind = kind or os.getenv("EMBEDDER", "sentence-transformers")
    min_score = float(os.getenv("RETRIEVAL_MIN_SCORE", MIN_SCORES[kind]))
    documents = load_documents(docs_dir)
    log.info("indexing %d tax documents with %s (min score %.2f)", len(documents), kind, min_score)
    return Retriever.from_documents(documents, make_embedder(kind), min_score=min_score)


def make_pgvector_retriever(kind: str | None = None, docs_dir: Path = TAX_DOCS_DIR) -> Retriever:
    """Index the tax pages into PostgreSQL + pgvector and search there.

    The table is rebuilt on each start (about 200 chunks), so it always matches the
    saved pages and the embedder's dimension.
    """
    import psycopg

    kind = kind or os.getenv("EMBEDDER", "sentence-transformers")
    min_score = float(os.getenv("RETRIEVAL_MIN_SCORE", MIN_SCORES[kind]))
    embedder = make_embedder(kind)
    url = database_url().replace("postgresql+psycopg://", "postgresql://")
    store = PgVectorStore(lambda: psycopg.connect(url), embedder.dimension)
    store.reset_table()
    chunks = [c for d in load_documents(docs_dir) for c in chunk_document(d)]
    store.add(chunks, embedder.embed([c.embedding_text for c in chunks]))
    log.info("indexed %d tax chunks into pgvector with %s (min score %.2f)", len(chunks), kind, min_score)
    return Retriever(embedder, store, min_score=min_score)


def vector_store_kind() -> str:
    default = "pgvector" if is_postgres(get_engine()) else "memory"
    return os.getenv("VECTOR_STORE", default)


def get_transaction_source(profile: Profile = Depends(current_profile)) -> TransactionSource:
    """FastAPI dependency: the signed-in profile's transactions (401 without a session)."""
    return DbTransactionSource(get_sessionmaker(), profile.id)


@lru_cache(maxsize=1)
def get_classifier() -> CategoryClassifier | None:
    """The trained category model, or ``None`` (logged) if ``ml/artifacts/`` is missing or
    its embedding model can't be loaded; imports then send every row to review."""
    try:
        return CategoryClassifier.load()
    except FileNotFoundError:
        log.warning("no trained category model in ml/artifacts; imports will need manual categories")
    except OSError:
        log.exception("the category model's embedding model could not be loaded; imports will need review")
    return None


def get_categorizer() -> Categorizer:
    return get_classifier() or NoCategorizer()


@lru_cache(maxsize=1)
def get_vision_client() -> VisionClient | None:
    """The receipt-reading model, or ``None`` when ``VISION_MODEL`` is not set."""
    return vision_client_from_env()


@lru_cache(maxsize=1)
def get_retriever() -> Retriever:
    return make_pgvector_retriever() if vector_store_kind() == "pgvector" else make_retriever()


@lru_cache(maxsize=1)
def get_llm_client() -> LLMClient:
    return client_from_env()


def get_agent(source: TransactionSource = Depends(get_transaction_source)) -> Agent:
    """FastAPI dependency: an agent whose tools see only the signed-in profile's
    transactions. The LLM client and retriever are shared."""
    tools = build_tools(source, get_retriever())
    return Agent(get_llm_client(), tools, router_prompt=os.getenv("ROUTER_PROMPT", "router.v3"))
