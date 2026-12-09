"""The request the OpenAI-compatible client sends, checked without a network."""

import json

import httpx
import pytest

from app.llm.client import OpenAICompatibleClient, client_from_env, vision_client_from_env


def _capture(client: OpenAICompatibleClient) -> list[dict]:
    """Route the client's requests to a fake server and record their JSON bodies."""
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"tool": "none"}'}}]})

    client._client = httpx.Client(base_url="http://llm.test/v1", transport=httpx.MockTransport(handler))
    return sent


def test_reasoning_effort_is_left_out_by_default():
    client = OpenAICompatibleClient(model="qwen2.5:3b")
    sent = _capture(client)
    assert client.complete_json("system", "user") == {"tool": "none"}
    assert "reasoning_effort" not in sent[0]
    assert sent[0]["temperature"] == 0


def test_reasoning_effort_is_sent_when_set(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("LLM_MODEL", "muse-ember-1.0")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "low")
    client = client_from_env()
    sent = _capture(client)
    client.complete_json("system", "user")
    assert sent[0]["model"] == "muse-ember-1.0"
    assert sent[0]["reasoning_effort"] == "low"


def test_images_are_sent_as_data_url_parts_of_the_user_message():
    client = OpenAICompatibleClient(model="muse-ember-1.0")
    sent = _capture(client)
    client.complete_json("system", "read this", images=[("image/png", b"\x89PNGfake")])
    user = sent[0]["messages"][1]
    assert user["role"] == "user"
    assert user["content"][0] == {"type": "text", "text": "read this"}
    image = {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBOR2Zha2U="}}
    assert user["content"][1] == image


def test_token_usage_is_added_up_across_calls():
    client = OpenAICompatibleClient(model="muse-ember-1.0")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "{}"}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
            },
        )

    client._client = httpx.Client(base_url="http://llm.test/v1", transport=httpx.MockTransport(handler))
    client.complete_json("s", "u")
    client.complete_json("s", "u")
    assert (client.prompt_tokens, client.completion_tokens) == (200, 40)


def test_vision_is_off_unless_a_vision_model_is_set(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("VISION_MODEL", raising=False)
    assert vision_client_from_env() is None


def test_vision_settings_fall_back_to_the_llm_settings(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("VISION_MODEL", "muse-ember-1.0")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.meta.ai/v1")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "low")
    monkeypatch.delenv("VISION_BASE_URL", raising=False)
    monkeypatch.delenv("VISION_REASONING_EFFORT", raising=False)
    client = vision_client_from_env()
    assert client is not None
    assert client.model == "muse-ember-1.0"
    assert str(client._client.base_url).rstrip("/") == "https://api.meta.ai/v1"
    assert client.reasoning_effort == "low"
