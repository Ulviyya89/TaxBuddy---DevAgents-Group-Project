"""LLM client for any OpenAI-compatible chat completions API.

That covers a local Ollama server (the default, free), and hosted APIs that offer the
same endpoint (e.g. Meta's Muse Ember at ``https://api.meta.ai/v1`` with model
``muse-ember-1.0``, Groq, Google Gemini's OpenAI-compatible endpoint, OpenRouter).
Configure with environment variables:

* ``LLM_BASE_URL`` — default ``http://localhost:11434/v1`` (Ollama)
* ``LLM_MODEL`` — default ``qwen2.5:3b``
* ``LLM_API_KEY`` — not needed for Ollama
* ``LLM_REASONING_EFFORT`` — optional, for reasoning models (e.g. ``low``); sent only when
  set. Muse Ember defaults to ``max``, which is slow and costly for short JSON replies.

Receipt scanning needs a model that reads images. It is off unless ``VISION_MODEL`` is
set (e.g. ``muse-ember-1.0``); ``VISION_BASE_URL``, ``VISION_API_KEY`` and
``VISION_REASONING_EFFORT`` fall back to the ``LLM_*`` values, so Ask Buddy can stay on
a local text model while receipts go to a hosted vision model.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
from collections.abc import Sequence
from typing import Protocol

import httpx

DEFAULT_BASE_URL = "http://localhost:11434/v1"
DEFAULT_MODEL = "qwen2.5:3b"

Image = tuple[str, bytes]  # (MIME type such as "image/png", file bytes)

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """The LLM could not be reached or did not return a JSON object."""


class LLMClient(Protocol):
    model: str

    def complete_json(self, system: str, user: str) -> dict:
        """Send one system + user message and return the reply parsed as a JSON object.

        Raises:
            LLMError: on a network/HTTP error or a reply that is not a JSON object.
        """
        ...


class VisionClient(Protocol):
    model: str

    def complete_json(self, system: str, user: str, images: Sequence[Image] = ()) -> dict:
        """Like ``LLMClient.complete_json``, with images attached to the user message."""
        ...


def parse_json_object(text: str) -> dict:
    """Parse a model reply as a JSON object, tolerating Markdown code fences."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMError(f"reply is not valid JSON: {text[:200]!r}") from exc
    if not isinstance(value, dict):
        raise LLMError(f"reply is not a JSON object: {text[:200]!r}")
    return value


class OpenAICompatibleClient:
    """Calls ``POST {base_url}/chat/completions`` with JSON output and temperature 0."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        api_key: str | None = None,
        timeout: float = 120.0,
        reasoning_effort: str | None = None,
    ):
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.prompt_tokens = self.completion_tokens = 0  # totals reported by the API, for cost
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.Client(base_url=base_url.rstrip("/"), headers=headers, timeout=timeout)

    def complete_json(self, system: str, user: str, images: Sequence[Image] = ()) -> dict:
        """Send one system + user message and return the reply as a JSON object.

        ``images`` are attached to the user message as base64 data URLs; only models
        that read images (``VISION_MODEL``) accept them.

        Raises:
            LLMError: the request failed or the reply was not a JSON object.
        """
        content: str | list[dict] = user
        if images:
            content = [{"type": "text", "text": user}] + [
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"},
                }
                for mime, data in images
            ]
        payload = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
        }
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort
        try:
            response = self._client.post("/chat/completions", json=payload)
            response.raise_for_status()
            body = response.json()
            reply = body["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            log.error("LLM request to %s failed: %s", self.model, exc)
            raise LLMError(f"LLM request failed: {exc}") from exc
        usage = body.get("usage") or {}
        self.prompt_tokens += int(usage.get("prompt_tokens") or 0)
        self.completion_tokens += int(usage.get("completion_tokens") or 0)
        return parse_json_object(reply or "")


def client_from_env() -> OpenAICompatibleClient:
    """Build the client from ``LLM_BASE_URL``, ``LLM_MODEL``, ``LLM_API_KEY`` and
    ``LLM_REASONING_EFFORT``."""
    return OpenAICompatibleClient(
        base_url=os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL),
        model=os.getenv("LLM_MODEL", DEFAULT_MODEL),
        api_key=os.getenv("LLM_API_KEY") or None,
        reasoning_effort=os.getenv("LLM_REASONING_EFFORT") or None,
    )


def vision_client_from_env() -> OpenAICompatibleClient | None:
    """The client for receipt photos, or ``None`` when ``VISION_MODEL`` is not set.

    ``VISION_BASE_URL``, ``VISION_API_KEY`` and ``VISION_REASONING_EFFORT`` fall back to
    the matching ``LLM_*`` variables.
    """
    model = os.getenv("VISION_MODEL")
    if not model:
        return None

    def setting(name: str, default: str | None = None) -> str | None:
        return os.getenv(f"VISION_{name}") or os.getenv(f"LLM_{name}") or default

    return OpenAICompatibleClient(
        base_url=setting("BASE_URL", DEFAULT_BASE_URL) or DEFAULT_BASE_URL,
        model=model,
        api_key=setting("API_KEY"),
        reasoning_effort=setting("REASONING_EFFORT"),
        timeout=180.0,
    )
