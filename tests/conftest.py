"""Shared test fixtures: a scripted LLM, a tiny tax corpus and the QA sample purchases."""

from __future__ import annotations

import os
import tempfile
from datetime import date
from decimal import Decimal

# Tests use a throwaway SQLite file, no scheduled job, and no embedding-model download.
_TEST_DB = os.path.join(tempfile.mkdtemp(prefix="taxbuddy-tests-"), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["ALERTS_INTERVAL_MINUTES"] = "0"
os.environ["EMBEDDER"] = "hashing"
os.environ["VECTOR_STORE"] = "memory"

import pytest  # noqa: E402

from app.agent.agent import Agent  # noqa: E402
from app.agent.tools import build_tools
from app.finance import InMemoryTransactionSource, Transaction
from app.llm.client import LLMError
from app.rag.documents import Document, Section
from app.rag.embeddings import HashingEmbedder
from app.rag.retriever import Retriever


class ScriptedLLM:
    """Returns queued replies in order; an exception instance in the queue is raised."""

    model = "scripted"

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls: list[tuple[str, str]] = []
        self.images: list = []

    def complete_json(self, system: str, user: str, images=()) -> dict:
        self.calls.append((system, user))
        self.images.append(list(images))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


TAX_DOCS = [
    Document(
        id="cra-t2202",
        title="T2202 Tuition and Enrolment Certificate",
        url="https://www.canada.ca/t2202",
        publisher="Canada Revenue Agency",
        sections=[
            Section(
                "What the T2202 is",
                [
                    "Designated educational institutions issue the T2202 tuition and enrolment "
                    "certificate to students. Students use it to claim the tuition tax credit."
                ],
            )
        ],
    ),
    Document(
        id="on-trillium",
        title="Ontario Trillium Benefit",
        url="https://www.ontario.ca/page/ontario-trillium-benefit",
        publisher="Government of Ontario",
        sections=[
            Section(
                "About the benefit",
                [
                    "The Ontario Trillium Benefit combines the Ontario energy and property tax "
                    "credit, the northern Ontario energy credit and the Ontario sales tax credit."
                ],
            )
        ],
    ),
]


def make_tx(id, day, desc, amount, category=None, account="chequing"):
    return Transaction(id, date.fromisoformat(day), desc, Decimal(amount), category, account)


QA_SAMPLE = [
    make_tx("1", "2026-11-03", "Demo Fresh Market", "-32.40", "Groceries"),
    make_tx("2", "2026-11-10", "Demo Corner Grocery", "-17.60", "Groceries"),
    make_tx("3", "2026-11-11", "Demo Bus Fare", "-10.00", "Transport"),
]


@pytest.fixture
def retriever() -> Retriever:
    return Retriever.from_documents(TAX_DOCS, HashingEmbedder(), min_score=0.2)


@pytest.fixture
def make_agent(retriever):
    def _make(*replies, router_prompt="router.v3"):
        llm = ScriptedLLM(*replies)
        tools = build_tools(InMemoryTransactionSource(QA_SAMPLE), retriever)
        return Agent(llm, tools, router_prompt=router_prompt, today=lambda: date(2026, 12, 6)), llm

    return _make


__all__ = ["LLMError", "ScriptedLLM"]


@pytest.fixture(autouse=True)
def fresh_database():
    """Every test starts with empty tables."""
    from app.db.database import get_engine, init_db
    from app.db.models import Base

    Base.metadata.drop_all(get_engine())
    init_db()
    yield


@pytest.fixture
def db_session():
    from app.db.database import get_sessionmaker

    with get_sessionmaker()() as session:
        yield session


TEST_PASSWORD = "correct horse battery"


def sign_up(client, email: str = "alex@example.com", password: str = TEST_PASSWORD):
    """Create an account through the API; the client keeps its session cookie."""
    response = client.post("/auth/register", json={"email": email, "password": password})
    assert response.status_code == 201, response.text
    return response


@pytest.fixture
def anonymous_api():
    """A client for the real app on the test database, signed in as nobody."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        yield client


@pytest.fixture
def api(anonymous_api):
    """A client signed in as a fresh test user (no LLM needed for these routes)."""
    sign_up(anonymous_api)
    return anonymous_api


@pytest.fixture
def profile(db_session):
    """A stored profile for tests that work below the API."""
    from app.db.models import Profile

    stored = Profile(display_name="Alex")
    db_session.add(stored)
    db_session.commit()
    return stored
