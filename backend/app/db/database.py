"""Database engine and sessions.

``DATABASE_URL`` picks the database. The app uses PostgreSQL (``docker compose up -d db``);
without the variable it falls back to a SQLite file in ``data/`` so tests and a quick look
need no server. Tables are created on startup (``init_db``); there are no migrations yet.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from .models import Base

REPO_ROOT = Path(__file__).resolve().parents[3]
SQLITE_FALLBACK = f"sqlite:///{REPO_ROOT / 'data' / 'taxbuddy.db'}"


def database_url() -> str:
    """The SQLAlchemy URL from ``DATABASE_URL``; plain ``postgresql://`` uses psycopg 3."""
    url = os.getenv("DATABASE_URL") or SQLITE_FALLBACK
    if url.startswith("postgresql://") or url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    return url


def is_postgres(engine: Engine) -> bool:
    return engine.dialect.name == "postgresql"


def make_engine(url: str) -> Engine:
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        # SQLite ignores foreign keys unless asked, so ON DELETE CASCADE would silently not run.
        event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    return engine


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return make_engine(database_url())


@lru_cache(maxsize=1)
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, closed afterwards."""
    with get_sessionmaker()() as session:
        yield session


def init_db(engine: Engine | None = None) -> None:
    """Create the pgvector extension (PostgreSQL only) and any missing tables."""
    engine = engine or get_engine()
    if is_postgres(engine):
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
