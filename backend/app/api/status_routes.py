"""What the Settings screen shows about the system: database, LLM, retrieval and model."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx
from fastapi import APIRouter
from sqlalchemy import func, select

from app.db.database import get_engine, get_sessionmaker
from app.db.models import AgentLog
from app.rag.documents import load_documents
from app.services import MIN_SCORES, TAX_DOCS_DIR, get_classifier, vector_store_kind

router = APIRouter(tags=["status"])


def _llm_reachable(base_url: str, model: str | None = None, api_key: str | None = None) -> bool:
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        response = httpx.get(f"{base_url.rstrip('/')}/models", headers=headers, timeout=2.0)
        if not (200 <= response.status_code < 300):
            return False
        if model:
            payload = response.json()
            if isinstance(payload, dict) and isinstance(payload.get("data"), list):
                ids = {item.get("id") for item in payload["data"] if isinstance(item, dict)}
                return model in ids or f"{model}:latest" in ids
        return True
    except (httpx.HTTPError, ValueError):
        return False


@router.get("/status")
def status() -> dict[str, Any]:
    """Which LLM, embedder, prompt version, vector store and classifier are in use.

    Never includes keys or connection strings.
    """
    base_url = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
    model = os.getenv("LLM_MODEL", "qwen2.5:3b")
    api_key = os.getenv("LLM_API_KEY") or None
    vision_model = os.getenv("VISION_MODEL") or None
    embedder = os.getenv("EMBEDDER", "sentence-transformers")
    classifier = get_classifier()
    with get_sessionmaker()() as session:
        questions = session.scalar(select(func.count()).select_from(AgentLog)) or 0
    return {
        "database": get_engine().dialect.name,
        "llm": {"model": model, "reachable": _llm_reachable(base_url, model=model, api_key=api_key)},
        "vision": {"model": vision_model, "enabled": bool(vision_model)},
        "router_prompt": os.getenv("ROUTER_PROMPT", "router.v3"),
        "retrieval": {
            "embedder": embedder,
            "vector_store": vector_store_kind(),
            "min_score": float(os.getenv("RETRIEVAL_MIN_SCORE", MIN_SCORES.get(embedder, 0))),
        },
        "classifier": None
        if classifier is None
        else {k: classifier.card[k] for k in ("model", "threshold", "trained_at") if k in classifier.card},
        "questions_answered": questions,
    }


@router.get("/tax/sources")
def tax_sources() -> list[dict[str, Any]]:
    """The official pages the Tax Learning Centre answers from."""
    sources = json.loads((TAX_DOCS_DIR.parent / "tax_sources.json").read_text())
    saved = {d.id: d for d in load_documents(TAX_DOCS_DIR)}
    return [
        {
            "id": s["id"],
            "title": s["title"],
            "url": s["url"],
            "publisher": s["publisher"],
            "sections": len(saved[s["id"]].sections) if s["id"] in saved else 0,
        }
        for s in sources
    ]
