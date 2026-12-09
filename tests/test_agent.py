"""Agent behaviour with a scripted LLM: tool choice is shown, numbers come from Python,
citations are checked, and failures degrade to safe answers."""

from decimal import Decimal

import pytest

from app.agent.agent import NO_EVIDENCE_ANSWER, OUT_OF_SCOPE_ANSWER, unsupported_amounts
from app.agent.prompts import load_prompt
from app.llm.client import LLMError, parse_json_object

GROCERY_ROUTE = {
    "tool": "spending_summary",
    "arguments": {"start_date": "2026-11-01", "end_date": "2026-11-30", "category": "Groceries"},
    "reason": "You asked for grocery spending in November 2026.",
}


def test_finance_question_uses_python_numbers_and_shows_tool_and_reason(make_agent):
    agent, llm = make_agent(GROCERY_ROUTE, {"answer": "You spent CAD 50.00 on Groceries in November 2026."})
    response = agent.ask("How much did I spend on groceries in November 2026?")
    assert response.status == "answered"
    assert response.tool.name == "spending_summary"
    assert response.tool.reason.startswith("You asked")
    assert response.data["spending"] == "50.00"
    assert response.explanation_source == "llm"
    assert "2026-12-06" in llm.calls[0][0]  # router prompt got today's date


HISTORY = [{"question": "How much did I spend on transport in November 2026?", "answer": "CAD 10.00."}]


def test_follow_up_is_rewritten_from_history_before_routing(make_agent):
    standalone = "How much did I spend on groceries in November 2026?"
    agent, llm = make_agent(
        {"question": standalone},
        GROCERY_ROUTE,
        {"answer": "You spent CAD 50.00 on Groceries in November 2026."},
    )
    response = agent.ask("And groceries?", HISTORY)
    assert llm.calls[0][0] == load_prompt("question_rewrite.v3")
    assert "transport in November 2026" in llm.calls[0][1]  # history reached the rewrite step
    assert standalone in llm.calls[1][1]  # the router saw the standalone question
    assert response.data["spending"] == "50.00"


def test_failed_rewrite_keeps_the_question_as_asked(make_agent):
    agent, llm = make_agent(
        LLMError("down"),
        GROCERY_ROUTE,
        {"answer": "You spent CAD 50.00 on Groceries in November 2026."},
    )
    response = agent.ask("How much did I spend on groceries in November 2026?", HISTORY)
    assert "groceries in November 2026" in llm.calls[1][1]
    assert response.status == "answered"


def test_no_history_means_no_rewrite_call(make_agent):
    agent, llm = make_agent(GROCERY_ROUTE, {"answer": "You spent CAD 50.00 on Groceries in November 2026."})
    agent.ask("How much did I spend on groceries in November 2026?", [])
    assert len(llm.calls) == 2


def test_one_category_question_has_no_income_or_surplus_to_misquote(make_agent):
    # "You had a surplus of CAD -50.00" is meaningless for one category, so the tool leaves both out.
    agent, _ = make_agent(GROCERY_ROUTE, {"answer": "You spent CAD 50.00 on Groceries in November 2026."})
    data = agent.ask("How much did I spend on groceries in November 2026?").data
    assert data["spending"] == "50.00"
    assert "surplus" not in data and "income" not in data


def test_income_category_question_keeps_income(make_agent):
    route = {**GROCERY_ROUTE, "arguments": {**GROCERY_ROUTE["arguments"], "category": "Income"}}
    agent, _ = make_agent(route, {"answer": "You earned nothing in November 2026."})
    data = agent.ask("How much income did I get in November 2026?").data
    assert "income" in data and "surplus" not in data


def test_recurring_data_separates_subscriptions_from_rent_and_bills(retriever):
    from datetime import date

    from app.agent.tools import build_tools
    from app.finance import InMemoryTransactionSource, Transaction

    rows = []
    for month in (9, 10, 11):
        rows.append(
            Transaction(f"n{month}", date(2026, month, 12), "NETFLIX.COM", Decimal("-16.49"), "Subscriptions")
        )
        rows.append(
            Transaction(
                f"r{month}", date(2026, month, 1), "Demo Property Mgmt", Decimal("-950.00"), "Housing"
            )
        )
    tools = build_tools(InMemoryTransactionSource(rows), retriever)
    tool = tools["recurring_payments"]
    data = tool.run(tool.args_model(), "What subscriptions do I pay for?").data
    assert data["subscriptions_monthly_cost"] == "16.49"
    assert data["all_regular_payments_monthly_cost"] == "966.49"


def test_answer_with_a_number_not_in_the_data_falls_back_to_the_computed_summary(make_agent):
    agent, _ = make_agent(GROCERY_ROUTE, {"answer": "You spent about CAD 55.00 on groceries."})
    response = agent.ask("How much did I spend on groceries in November 2026?")
    assert response.explanation_source == "template"
    assert "CAD 50.00" in response.answer and "55.00" not in response.answer


def test_unsupported_amounts_ignores_dates_and_counts():
    data = {"spending": "50.00", "transaction_count": 2}
    assert unsupported_amounts("CAD 50.00 across 2 purchases on 2026-11-30", data) == set()
    assert unsupported_amounts("$60 in total", data) == {Decimal("60.00")}


def test_tax_answer_cites_only_retrieved_passages(make_agent):
    agent, _ = make_agent(
        {
            "tool": "search_tax_guidance",
            "arguments": {"query": "What is a T2202 tuition certificate"},
            "reason": "Tax slip.",
        },
        {
            "answer": "Schools issue the T2202 so students can claim the tuition tax credit.",
            "sources": [1, 7],
        },
    )
    response = agent.ask("What is a T2202?")
    assert response.status == "answered"
    assert [s.url for s in response.sources] == ["https://www.canada.ca/t2202"]  # [7] was dropped
    assert response.disclaimer


def test_unknown_place_gets_no_match_without_calling_the_llm_again(make_agent):
    agent, llm = make_agent(
        {
            "tool": "search_tax_guidance",
            "arguments": {"query": "Maple Moon County rebate rules"},
            "reason": "Tax rule.",
        }
    )
    response = agent.ask("Maple Moon County rebate rules?")
    assert response.status == "no_match"
    assert response.answer == NO_EVIDENCE_ANSWER
    assert response.sources == []
    assert len(llm.calls) == 1


def test_model_saying_passages_do_not_answer_gives_no_match(make_agent):
    agent, _ = make_agent(
        {
            "tool": "search_tax_guidance",
            "arguments": {"query": "T2202 tuition certificate penalty"},
            "reason": "Tax.",
        },
        {"answer": "", "sources": [], "no_match": True},
    )
    assert agent.ask("What is the late penalty for a T2202?").status == "no_match"


def test_off_topic_question_routes_to_none(make_agent):
    agent, _ = make_agent({"tool": "none", "arguments": {}, "reason": "Not about money or taxes."})
    response = agent.ask("Write me a poem about the weather")
    assert (response.status, response.answer) == ("no_match", OUT_OF_SCOPE_ANSWER)
    assert response.tool.name == "none"


@pytest.mark.parametrize(
    "route",
    [
        {"tool": "delete_everything", "arguments": {}, "reason": "?"},
        {
            "tool": "spending_summary",
            "arguments": {"start_date": "2026-11-30", "end_date": "2026-11-01"},
            "reason": "?",
        },
        {"tool": "spending_summary", "arguments": {"start_date": "November"}, "reason": "?"},
    ],
)
def test_bad_tool_or_arguments_give_a_readable_error(make_agent, route):
    agent, _ = make_agent(route)
    response = agent.ask("How much did I spend?")
    assert response.status == "error"
    assert response.answer


def test_llm_outage_is_reported_not_raised(make_agent):
    agent, _ = make_agent(LLMError("connection refused"))
    assert agent.ask("How much did I spend?").status == "error"


def test_llm_failure_while_explaining_still_returns_the_computed_answer(make_agent):
    agent, _ = make_agent(GROCERY_ROUTE, LLMError("timeout"))
    response = agent.ask("How much did I spend on groceries in November 2026?")
    assert (response.status, response.explanation_source) == ("answered", "template")
    assert "CAD 50.00" in response.answer


def test_every_router_version_renders_the_tool_catalogue(make_agent):
    for version in ("router.v1", "router.v2", "router.v3"):
        agent, llm = make_agent({"tool": "none", "arguments": {}, "reason": "x"}, router_prompt=version)
        agent.ask("hello")
        assert "search_tax_guidance" in llm.calls[0][0]
        assert "{{" not in llm.calls[0][0]


def test_prompt_names_are_validated():
    with pytest.raises(ValueError):
        load_prompt("../secrets")


def test_json_replies_in_code_fences_are_parsed_and_non_objects_rejected():
    assert parse_json_object('```json\n{"answer": "ok"}\n```') == {"answer": "ok"}
    with pytest.raises(LLMError):
        parse_json_object("[1, 2]")


@pytest.mark.parametrize("placeholder", ["null", "None", "all", " "])
def test_placeholder_category_means_all_categories(make_agent, placeholder):
    # Failure F3 in the router.v3 evaluation: the model sent "category": "null".
    route = {
        "tool": "spending_summary",
        "arguments": {"start_date": "2026-11-01", "end_date": "2026-11-30", "category": placeholder},
        "reason": "Spending.",
    }
    agent, _ = make_agent(route, {"answer": "You spent CAD 60.00."})
    assert agent.ask("How much did I spend in November 2026?").data["spending"] == "60.00"


def test_unsupported_amounts_catches_word_currency_counts_and_huge_numbers():
    data = {"spending": "50.00", "transaction_count": 2}
    assert unsupported_amounts("You spent 500 dollars", data) == {Decimal("500.00")}
    assert unsupported_amounts("You spent 500 CAD", data) == {Decimal("500.00")}
    # transaction_count (2) must not legitimize CAD 2.00 as a dollar amount.
    assert unsupported_amounts("You spent CAD 2.00", data) == {Decimal("2.00")}
    # Overlong numbers must not raise InvalidOperation.
    huge = "9" * 40
    assert unsupported_amounts(f"CAD {huge}", data) == {Decimal(huge)}


def test_boolean_source_index_is_rejected(make_agent):
    agent, _ = make_agent(
        {"tool": "search_tax_guidance", "arguments": {"query": "What is a T2202?"}, "reason": "Tax."},
        {"answer": "Schools issue T2202.", "sources": [True]},
    )
    assert agent.ask("What is a T2202?").status == "no_match"


def test_tax_llm_error_fails_closed_instead_of_serving_raw_snippet(make_agent):
    agent, _ = make_agent(
        {"tool": "search_tax_guidance", "arguments": {"query": "What is a T2202?"}, "reason": "Tax."},
        LLMError("timeout"),
    )
    response = agent.ask("What is a T2202?")
    assert response.status == "error"
    assert response.sources == []
    assert response.disclaimer


def test_placeholder_dates_and_unexpected_period_args(make_agent):
    ok_route = {
        "tool": "spending_summary",
        "arguments": {"start_date": "null", "end_date": ""},
        "reason": "All spending.",
    }
    agent, _ = make_agent(ok_route, {"answer": "You spent CAD 60.00."})
    assert agent.ask("How much did I spend?").status == "answered"

    bad_route = {
        "tool": "spending_summary",
        "arguments": {"month": "2026-11"},
        "reason": "November spending.",
    }
    bad_agent, _ = make_agent(bad_route)
    assert bad_agent.ask("How much did I spend in November?").status == "error"


def test_tool_runtime_exception_returns_error_response(make_agent):
    agent, _ = make_agent(GROCERY_ROUTE)
    orig = agent.tools["spending_summary"]

    def boom(_args, _q):
        raise RuntimeError("db offline")

    from dataclasses import replace

    agent.tools["spending_summary"] = replace(orig, run=boom)
    response = agent.ask("How much did I spend?")
    assert response.status == "error"
    assert response.tool.name == "spending_summary"


def test_food_alias_sums_groceries_and_dining_instead_of_zero(retriever):
    from datetime import date

    from app.agent.agent import Agent
    from app.agent.tools import build_tools
    from app.finance import InMemoryTransactionSource
    from tests.conftest import ScriptedLLM, make_tx

    txs = [
        make_tx("1", "2026-11-03", "Demo Fresh Market", "-32.40", "Groceries"),
        make_tx("2", "2026-11-05", "Demo Cafe", "-17.60", "Dining"),
        make_tx("3", "2026-11-06", "Bus", "-10.00", "Transport"),
    ]
    llm = ScriptedLLM(
        {"tool": "spending_summary", "arguments": {"category": "Food"}, "reason": "Asked about food."},
        {"answer": "You spent CAD 50.00 on food (Groceries CAD 32.40 and Dining CAD 17.60)."},
    )
    tools = build_tools(InMemoryTransactionSource(txs), retriever)
    agent = Agent(llm, tools, today=lambda: date(2026, 12, 6))
    response = agent.ask("How much did I blow on food?")
    assert response.status == "answered"
    assert response.data["spending"] == "50.00"
    assert response.data["matched_categories"] == ["Groceries", "Dining"]
    assert "50.00" in response.answer

    # If the LLM drops one of the umbrella categories and omits the combined total, fall back to template.
    partial_llm = ScriptedLLM(
        {"tool": "spending_summary", "arguments": {"category": "Food"}, "reason": "Asked about food."},
        {"answer": "You spent CAD 17.60 on Dining."},
    )
    partial_agent = Agent(partial_llm, tools, today=lambda: date(2026, 12, 6))
    fallback = partial_agent.ask("How much did I spend on food?")
    assert fallback.explanation_source == "template"
    assert "CAD 50.00" in fallback.answer and "Groceries CAD 32.40" in fallback.answer


def test_unknown_category_lists_real_categories_instead_of_claiming_zero(make_agent):
    route = {
        "tool": "spending_summary",
        "arguments": {"category": "Dragons"},
        "reason": "Asked about dragons.",
    }
    agent, llm = make_agent(route)
    response = agent.ask("How much did I spend on dragons?")
    assert response.status == "answered"
    assert response.explanation_source == "template"
    assert len(llm.calls) == 1  # skips phrasing LLM so it never invents CAD 0.00
    assert "CAD 0.00" not in response.answer
    assert "Groceries" in response.answer
    assert response.data["unknown_category"] == "Dragons"
    assert "Groceries" in response.data["available_categories"]


def test_ask_stream_yields_routed_and_tool_result_before_done(make_agent):
    agent, _ = make_agent(GROCERY_ROUTE, {"answer": "You spent CAD 50.00 on Groceries in November 2026."})
    events = list(agent.ask_stream("How much did I spend on groceries in November 2026?"))
    assert [e["type"] for e in events] == ["status", "routed", "tool_result", "done"]
    assert events[1]["tool"]["name"] == "spending_summary"
    assert events[2]["data"]["spending"] == "50.00"
    assert events[3]["response"]["answer"].startswith("You spent CAD 50.00")


def test_agent_stream_endpoint_returns_sse_and_logs(api, retriever):
    import json
    from datetime import date

    from app.agent.agent import Agent
    from app.agent.tools import build_tools
    from app.finance import InMemoryTransactionSource
    from app.main import app
    from app.services import get_agent
    from tests.conftest import QA_SAMPLE, ScriptedLLM

    llm = ScriptedLLM(GROCERY_ROUTE, {"answer": "You spent CAD 50.00 on Groceries in November 2026."})
    agent = Agent(
        llm, build_tools(InMemoryTransactionSource(QA_SAMPLE), retriever), today=lambda: date(2026, 12, 6)
    )
    app.dependency_overrides[get_agent] = lambda: agent
    try:
        res = api.post("/agent/ask/stream", json={"question": "How much did I spend on groceries?"})
        assert res.status_code == 200
        assert "text/event-stream" in res.headers["content-type"]
        frames = [
            json.loads(line.removeprefix("data: "))
            for line in res.text.splitlines()
            if line.startswith("data: ")
        ]
        assert [f["type"] for f in frames] == ["status", "routed", "tool_result", "done"]
        assert frames[2]["data"]["spending"] == "50.00"
        assert frames[3]["response"]["status"] == "answered"
        assert api.get("/status").json()["questions_answered"] == 1
    finally:
        app.dependency_overrides.clear()
