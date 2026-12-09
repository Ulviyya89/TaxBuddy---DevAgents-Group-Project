"""API routes for Ask Buddy, the Tax Learning Centre and spending analytics.

Every question is logged to ``agent_logs`` (tool, reason, status, latency) so the team
can see how the agent behaves in use.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterator
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.agent.agent import Agent
from app.agent.schemas import AgentResponse
from app.agent.tools import to_jsonable
from app.auth import current_profile
from app.db.database import get_session, get_sessionmaker
from app.db.models import AgentLog, Profile
from app.finance import (
    TransactionSource,
    find_recurring_payments,
    monthly_totals,
    suggest_savings,
    summarize,
)
from app.services import get_agent, get_transaction_source

router = APIRouter()
log = logging.getLogger(__name__)


class ConversationTurn(BaseModel):
    question: str = Field(max_length=1000)
    answer: str = Field(max_length=1500)


class AskRequest(BaseModel):
    history: list[ConversationTurn] = Field(default_factory=list, max_length=4)

    question: str = Field(min_length=1, max_length=1000, examples=["What is a T2202?"])

    @field_validator("question")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must not be blank")
        return value.strip()


def _check_period(start: date | None, end: date | None) -> None:
    if start and end and start > end:
        raise HTTPException(status_code=400, detail="start must be on or before end")


def _log_response(session: Session, profile_id: int, response: AgentResponse, started: float) -> None:
    session.add(
        AgentLog(
            profile_id=profile_id,
            question=response.question,
            status=response.status,
            tool=response.tool.name[:40] if response.tool else None,
            reason=response.tool.reason if response.tool else "",
            explanation_source=response.explanation_source,
            prompt_version=response.prompt_version,
            source_count=len(response.sources),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
    )
    session.commit()


@router.post("/agent/ask", response_model=AgentResponse, tags=["ai"])
def ask(
    request: AskRequest,
    agent: Agent = Depends(get_agent),
    session: Session = Depends(get_session),
    profile: Profile = Depends(current_profile),
) -> AgentResponse:
    """Ask Buddy and the Tax Learning Centre: the agent picks a tool and answers.

    The response shows the tool called, why, the computed data and any sources.
    """
    started = time.perf_counter()
    response = (
        agent.ask(request.question, [t.model_dump() for t in request.history])
        if request.history
        else agent.ask(request.question)
    )
    _log_response(session, profile.id, response, started)
    return response


@router.post("/agent/ask/stream", tags=["ai"])
def ask_stream(
    request: AskRequest, agent: Agent = Depends(get_agent), profile: Profile = Depends(current_profile)
) -> StreamingResponse:
    """Stream Ask Buddy progress as Server-Sent Events: routed tool, computed data/sources,
    then the final guarded answer."""
    started, profile_id = time.perf_counter(), profile.id

    def events() -> Iterator[str]:
        history = [t.model_dump() for t in request.history]
        stream = (
            agent._ask_events(request.question, history) if history else agent._ask_events(request.question)
        )
        for event in stream:
            if event["type"] == "done":
                response: AgentResponse = event["response"]
                with get_sessionmaker()() as session:
                    _log_response(session, profile_id, response, started)
                payload = {"type": "done", "response": response.model_dump()}
            else:
                payload = event
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/analytics/summary", tags=["analytics"])
def spending_summary(
    start: date | None = None,
    end: date | None = None,
    category: str | None = None,
    source: TransactionSource = Depends(get_transaction_source),
) -> dict[str, Any]:
    """Income, spending, surplus and spending by category for a period."""
    _check_period(start, end)
    return to_jsonable(summarize(source.list_transactions(), start, end, category))


@router.get("/analytics/monthly", tags=["analytics"])
def monthly(source: TransactionSource = Depends(get_transaction_source)) -> list[dict[str, Any]]:
    """Income, spending and surplus per month, for the dashboard trend chart."""
    return to_jsonable(monthly_totals(source.list_transactions()))


@router.get("/analytics/recurring", tags=["analytics"])
def recurring(source: TransactionSource = Depends(get_transaction_source)) -> list[dict[str, Any]]:
    """Subscriptions and regular payments with their next expected date."""
    return to_jsonable(find_recurring_payments(source.list_transactions()))


@router.get("/analytics/savings", tags=["analytics"])
def savings(
    start: date | None = None,
    end: date | None = None,
    source: TransactionSource = Depends(get_transaction_source),
) -> dict[str, Any]:
    """Savings suggestions and the potential monthly saving for a period."""
    _check_period(start, end)
    plan = suggest_savings(source.list_transactions(), start, end)
    if plan is None:
        raise HTTPException(status_code=404, detail="no transactions in that period")
    return to_jsonable(plan)
