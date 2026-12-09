"""Spend tracking for evaluation runs on paid models, so a run stops at a budget.

Prices are USD per million tokens, from https://dev.meta.ai/docs/pricing-rate-limits
(checked 2026-12-07; requests up to 200K input tokens). A model not listed (such as a
local Ollama model) costs nothing.
"""

from __future__ import annotations

from decimal import Decimal

from app.llm.client import OpenAICompatibleClient

PRICES_PER_MILLION = {"muse-ember-1.0": (Decimal("0.10"), Decimal("0.50"))}  # (input, output)
DEFAULT_MAX_COST = Decimal("2.00")


class BudgetExceeded(RuntimeError):
    """The run has spent more than its ``--max-cost``."""


def spent(clients: list[OpenAICompatibleClient]) -> Decimal:
    """Estimated USD spent so far by ``clients``, from the token counts the API reported."""
    total = Decimal("0")
    for client in clients:
        price_in, price_out = PRICES_PER_MILLION.get(client.model, (Decimal("0"), Decimal("0")))
        total += (client.prompt_tokens * price_in + client.completion_tokens * price_out) / 1_000_000
    return total


def check_budget(clients: list[OpenAICompatibleClient], max_cost: Decimal) -> Decimal:
    """Return the spend so far, or raise ``BudgetExceeded`` once it passes ``max_cost``."""
    cost = spent(clients)
    if cost > max_cost:
        raise BudgetExceeded(f"spent about USD {cost:.4f}, over the USD {max_cost} limit; stopping")
    return cost
