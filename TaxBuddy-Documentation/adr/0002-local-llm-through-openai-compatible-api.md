# ADR-0002: Run the LLM locally with Ollama, called through an OpenAI-compatible API

**Status:** proposed (needs team agreement)
**Date:** 2026-12-06

## Context

The proposal commits to "a free-tier or local LLM". The agent needs JSON output for
tool choice and answers, and the demo must work on a laptop from the README without a
paid account. Free-tier hosted APIs have rate limits that a 20-question evaluation or a
live demo can hit, and each needs its own key. Ollama runs models locally on the team's
Macs and serves the OpenAI-compatible `/v1/chat/completions` endpoint, as do several
free-tier hosts (Groq, Google Gemini's compatibility endpoint, OpenRouter).

## Decision

We will call the LLM through one small HTTP client for the OpenAI-compatible chat API
(`backend/app/llm/client.py`), configured by `LLM_BASE_URL`, `LLM_MODEL` and
`LLM_API_KEY`. The default is a local Ollama server running `qwen2.5:3b` (1.9 GB, JSON
mode, temperature 0). The agent does its own tool calling with JSON replies rather than
the provider's native tool-calling API, so any model that can follow a JSON format works.

## Consequences

**Easier:**

- No API key, cost or rate limit for development, evaluation or the demo.
- Switching to a hosted model is a change to `.env`, not to code.
- Synthetic prompts never leave the laptop.

**Harder / we accept:**

- Each machine needs Ollama and a 1.9 GB model download. Answers take a few seconds.
- A 3B model makes more routing and formatting mistakes than large hosted models, so the
  Python guards (number check, citation check, no-match threshold) carry more weight.
- Evaluation scores are only comparable when the same model is used.

## Alternatives considered

- **Claude, OpenAI or Gemini through their own SDKs** (rejected): paid or rate-limited
  keys and a provider-specific client, while the proposal asks for free or local.
- **LangChain or LlamaIndex agents** (rejected): the agent is one routing call plus one
  answer call. Plain Python is easier for every member to explain in the Q&A.
- **Native tool-calling API** (rejected): support differs across small local models.
  JSON replies work with all of them.
