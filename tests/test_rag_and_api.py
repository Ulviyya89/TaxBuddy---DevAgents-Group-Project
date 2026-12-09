"""Retrieval, chunking, ingestion parsing and the HTTP API."""

from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.finance import InMemoryTransactionSource
from app.rag.documents import Document, Section, chunk_document, load_documents
from app.rag.ingest import parse_sections
from app.rag.retriever import Retriever, codes_in

from .conftest import QA_SAMPLE, sign_up


def test_retriever_ranks_the_relevant_official_page_first(retriever):
    result = retriever.retrieve("What is the T2202 tuition certificate?")
    assert not result.no_match
    assert result.matches[0].chunk.doc_id == "cra-t2202"


def test_retriever_reports_no_match_below_threshold(retriever):
    assert retriever.retrieve("best pizza recipe").no_match


def test_chunks_stay_under_the_size_cap_and_within_one_heading():
    long_text = " ".join(f"Sentence number {i} about tuition credits." for i in range(200))
    doc = Document(
        "d", "Title", "https://example.org", "CRA", [Section("A", [long_text]), Section("B", ["Short."])]
    )
    chunks = chunk_document(doc, max_chars=300)
    assert all(len(c.text) <= 300 for c in chunks)
    assert chunks[-1].heading == "B" and chunks[-1].text == "Short."


def test_saved_tax_corpus_loads_with_urls():
    docs = load_documents(Path(__file__).parents[1] / "data" / "tax_docs")
    assert len(docs) >= 10
    assert all(d.url.startswith(("https://www.canada.ca/", "https://www.ontario.ca/")) for d in docs)


def test_ingest_parser_keeps_main_content_and_drops_navigation_and_footer():
    html = """<html><body><nav><li>Home</li></nav><main>
      <h1>T4 slip</h1><p>Intro text.</p>
      <h2>On this page</h2><li>Box 14</li>
      <h2>Box 14</h2><p>Enter this amount on line 10100.</p>
      <h2>Page details</h2><p>Date modified: 2026-01-01</p>
    </main></body></html>"""
    assert parse_sections(html) == [
        {"heading": "T4 slip", "paragraphs": ["Intro text."]},
        {"heading": "Box 14", "paragraphs": ["Enter this amount on line 10100."]},
    ]


@pytest.fixture
def client(make_agent):
    from app.main import app
    from app.services import get_agent, get_transaction_source

    agent, _ = make_agent(
        {
            "tool": "spending_summary",
            "arguments": {"start_date": "2026-11-01", "end_date": "2026-11-30"},
            "reason": "Spending.",
        },
        {"answer": "You spent CAD 60.00 in November 2026."},
    )
    app.dependency_overrides[get_agent] = lambda: agent
    app.dependency_overrides[get_transaction_source] = lambda: InMemoryTransactionSource(QA_SAMPLE)
    signed_in = TestClient(app)
    sign_up(signed_in)
    yield signed_in
    app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "database": "ok"}


def test_ask_endpoint_returns_tool_reason_and_data(client):
    body = client.post("/agent/ask", json={"question": "How much did I spend in November 2026?"}).json()
    assert body["status"] == "answered"
    assert body["tool"]["name"] == "spending_summary"
    assert body["data"]["spending"] == "60.00"


def test_ask_endpoint_limits_conversation_history(client):
    turn = {"question": "How much did I spend?", "answer": "CAD 10.00."}
    response = client.post("/agent/ask", json={"question": "And groceries?", "history": [turn] * 5})
    assert response.status_code == 422


def test_ask_endpoint_rejects_blank_questions_with_a_clear_message(client):
    response = client.post("/agent/ask", json={"question": "   "})
    assert response.status_code == 422
    assert "blank" in response.text


def test_analytics_summary_and_bad_period(client):
    body = client.get("/analytics/summary", params={"start": "2026-11-01", "end": "2026-11-30"}).json()
    assert (body["spending"], body["spending_by_category"][0]["category"]) == ("60.00", "Groceries")
    bad = client.get("/analytics/summary", params={"start": "2026-12-01", "end": "2026-11-01"})
    assert bad.status_code == 400 and "start" in bad.json()["detail"]


def test_analytics_savings_404_when_no_data(client):
    response = client.get("/analytics/savings", params={"start": "2020-01-01", "end": "2020-01-31"})
    assert response.status_code == 404


class _FlatEmbedder:
    """Gives every text the same vector, so only the keyword rerank decides the order."""

    dimension, name = 2, "flat"

    def embed(self, texts):
        return np.tile(np.array([[1.0, 0.0]], dtype=np.float32), (len(texts), 1))


def test_rerank_prefers_the_passage_with_the_exact_box_number():
    # Failure T3 in the router.v3 evaluation: "box 14" retrieved the Box 34 passage.
    doc = Document(
        "t4",
        "T4 slip",
        "https://www.canada.ca/t4",
        "CRA",
        [
            Section("Box 34 - Personal use of employer's automobile", ["See line 10100."]),
            Section("Box 14 - Employment income - line 10100", ["Enter this amount on line 10100."]),
        ],
    )
    assert codes_in("Which line does box 14 of my T4 go on?") == {"14", "t4"}
    retriever = Retriever.from_documents([doc], _FlatEmbedder(), min_score=0.5, top_k=1)
    [top] = retriever.retrieve("Which line does box 14 of my T4 go on?").matches
    assert top.chunk.heading.startswith("Box 14")
    assert top.score == pytest.approx(1.0)  # reported score is still the cosine similarity


def test_original_question_rescues_a_rewrite_that_lost_the_key_phrase(retriever):
    # Failure T3 (router.v3): the rewrite dropped the words that identify the passage.
    lost = retriever.retrieve("benefit combining credits")
    rescued = retriever.retrieve(
        "benefit combining credits", also=["What is the T2202 tuition and enrolment certificate?"]
    )
    assert all(m.chunk.doc_id != "cra-t2202" for m in lost.matches)
    assert rescued.matches[0].chunk.doc_id == "cra-t2202"


def test_agent_log_truncates_overlong_tool_name(make_agent, db_session):
    from app.db.models import AgentLog
    from app.main import app
    from app.services import get_agent

    long_tool = "x" * 120
    agent, _ = make_agent({"tool": long_tool, "arguments": {}, "reason": "rogue"})
    app.dependency_overrides[get_agent] = lambda: agent
    try:
        client = TestClient(app)
        sign_up(client)
        res = client.post("/agent/ask", json={"question": "test"})
        assert res.status_code == 200
        logged = db_session.query(AgentLog).one()
        assert len(logged.tool) == 40
    finally:
        app.dependency_overrides.clear()


def test_llm_reachable_checks_2xx_and_model_list(monkeypatch):
    import httpx

    from app.api.status_routes import _llm_reachable

    class _Resp:
        def __init__(self, status_code, payload):
            self.status_code, self._payload = status_code, payload

        def json(self):
            return self._payload

    monkeypatch.setattr(httpx, "get", lambda *a, **kw: _Resp(401, {}))
    assert _llm_reachable("http://example", model="qwen2.5:3b") is False

    monkeypatch.setattr(httpx, "get", lambda *a, **kw: _Resp(200, {"data": [{"id": "llama3:latest"}]}))
    assert _llm_reachable("http://example", model="qwen2.5:3b") is False
    assert _llm_reachable("http://example", model="llama3") is True


def test_codes_in_ignores_calendar_years_and_retrieve_filters_before_truncating():
    from app.rag.documents import Chunk
    from app.rag.store import InMemoryVectorStore

    assert codes_in("T4 box 14 in 2026") == {"t4", "14"}

    # Chunk A is below min_score (0.45) but carries code "14" (+0.15 -> rank 0.60);
    # Chunk B is above min_score (0.55) without the code. top_k=1 must keep B, not evict it.
    store = InMemoryVectorStore()
    chunk_a = Chunk("a#0", "a", "Doc A", "https://example.org/a", "H", "mentions box 14")
    chunk_b = Chunk("b#0", "b", "Doc B", "https://example.org/b", "H", "employment income guide")
    store.add(
        [chunk_a, chunk_b],
        np.array([[0.45, 0.893], [0.55, 0.835]], dtype=np.float32),
    )

    class _QueryEmbedder:
        dimension, name = 2, "q"

        def embed(self, texts):
            return np.tile(np.array([[1.0, 0.0]], dtype=np.float32), (len(texts), 1))

    result = Retriever(_QueryEmbedder(), store, min_score=0.5, top_k=1).retrieve("box 14 employment")
    assert [m.chunk.id for m in result.matches] == ["b#0"]
    assert result.best_score == pytest.approx(0.55)


def test_ingest_preserves_parent_heading_hierarchy_and_load_keeps_retrieved_on():
    html = """<main>
      <h1>Ontario Trillium Benefit</h1>
      <h2>Northern Ontario Energy Credit</h2>
      <h3>Credit amount</h3><p>Up to $189.</p>
      <h2>Ontario Sales Tax Credit</h2>
      <h3>Credit amount</h3><p>Up to $378.</p>
    </main>"""
    sections = parse_sections(html)
    assert [s["heading"] for s in sections] == [
        "Northern Ontario Energy Credit > Credit amount",
        "Ontario Sales Tax Credit > Credit amount",
    ]
    docs = load_documents(Path(__file__).parents[1] / "data" / "tax_docs")
    assert all(d.retrieved_on for d in docs)


def test_vector_store_upserts_in_memory_and_pgvector_guards_zero_vector():
    from app.rag.documents import Chunk
    from app.rag.store import InMemoryVectorStore, PgVectorStore

    store = InMemoryVectorStore()
    c1 = Chunk("d#0", "d", "Old", "https://example.org", "H", "old text")
    c2 = Chunk("d#0", "d", "New", "https://example.org", "H", "new text")
    v = np.array([[1.0, 0.0]], dtype=np.float32)
    store.add([c1], v)
    store.add([c2], v)
    assert len(store) == 1 and store.search(v[0], 1)[0].chunk.title == "New"

    pg = PgVectorStore(lambda: (_ for _ in ()).throw(AssertionError("should not connect")), dimension=2)
    assert pg.search(np.zeros(2, dtype=np.float32), 3) == []
