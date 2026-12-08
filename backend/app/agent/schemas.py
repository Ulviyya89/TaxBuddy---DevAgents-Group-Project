"""The agent's fixed output format, returned by the API and shown by the UI."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class SourceRef(BaseModel):
    """An official passage that supports a tax answer."""

    title: str
    url: str
    heading: str
    snippet: str
    score: float = Field(description="Cosine similarity between the question and the passage")


class ToolCall(BaseModel):
    """Which tool the agent called and why, so the UI can show it."""

    name: str
    reason: str
    arguments: dict[str, Any] = {}


class AgentResponse(BaseModel):
    question: str
    status: Literal["answered", "no_match", "error"]
    answer: str
    tool: ToolCall | None = None
    data: dict[str, Any] | None = Field(
        default=None, description="Numbers computed in Python by the tool; the answer must agree"
    )
    sources: list[SourceRef] = []
    explanation_source: Literal["llm", "template", "none"] = Field(
        description="llm: the model wrote the answer; template: a fixed sentence built from "
        "the computed data (used when the model failed or stated a number not in the data)"
    )
    prompt_version: str
    disclaimer: str | None = None
