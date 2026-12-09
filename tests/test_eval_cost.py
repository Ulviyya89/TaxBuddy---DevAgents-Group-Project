"""The spend guard that stops paid evaluation runs."""

from decimal import Decimal

import pytest

from app.evaluation.cost import BudgetExceeded, check_budget, spent
from app.llm.client import OpenAICompatibleClient


def _client(model: str, prompt_tokens: int, completion_tokens: int) -> OpenAICompatibleClient:
    client = OpenAICompatibleClient(model=model)
    client.prompt_tokens, client.completion_tokens = prompt_tokens, completion_tokens
    return client


def test_muse_ember_spend_uses_its_input_and_output_prices():
    # 1M in at USD 0.10 + 2M out at USD 0.50 = USD 1.10
    assert spent([_client("muse-ember-1.0", 1_000_000, 2_000_000)]) == Decimal("1.10")


def test_a_local_model_costs_nothing():
    assert spent([_client("qwen2.5:3b", 5_000_000, 5_000_000)]) == 0


def test_the_run_stops_once_spend_passes_the_limit():
    assert check_budget([_client("muse-ember-1.0", 1_000_000, 0)], Decimal("2.00")) == Decimal("0.10")
    with pytest.raises(BudgetExceeded):
        check_budget([_client("muse-ember-1.0", 0, 5_000_000)], Decimal("2.00"))
