"""The agent's tools. Financial tools compute with the calculation engine; the tax tool
retrieves official passages. Each returns data plus a fixed-sentence summary, so an
answer is always available even when the LLM fails."""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.categories import CATEGORIES
from app.finance import (
    Transaction,
    TransactionSource,
    find_recurring_payments,
    suggest_savings,
    summarize,
)
from app.finance.models import INCOME_CATEGORY, same_category
from app.rag.retriever import Retriever

from .schemas import SourceRef


def to_jsonable(value: Any) -> Any:
    """Convert dataclasses, Decimals and dates into JSON-safe values (money as '50.00')."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_jsonable(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, dict):
        return {k: to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


def cad(amount: Decimal) -> str:
    return f"CAD {amount:,.2f}"


@dataclass
class ToolResult:
    data: dict[str, Any]
    summary: str
    sources: list[SourceRef] = field(default_factory=list)
    no_match: bool = False
    force_template: bool = False


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args_model: type[BaseModel]
    run: Callable[[Any, str], ToolResult]  # (validated arguments, the user's question)

    def catalogue_entry(self) -> str:
        """One tool as the router prompt lists it: name, purpose, argument schema."""
        properties = self.args_model.model_json_schema().get("properties", {})
        args = {
            name: {k: v for k, v in spec.items() if k in ("type", "anyOf", "description", "format")}
            for name, spec in properties.items()
        }
        return f"- {self.name}: {self.description}\n  arguments: {json.dumps(args)}"


class _Args(BaseModel):
    model_config = ConfigDict(extra="ignore")


PLACEHOLDER_VALUES = {"", "null", "none", "all", "any", "n/a", "total", "everything"}

# Plain-English words people type that map to one or more TaxBuddy categories.
CATEGORY_ALIASES: dict[str, tuple[str, ...]] = {
    "food": ("Groceries", "Dining"),
    "foods": ("Groceries", "Dining"),
    "meal": ("Groceries", "Dining"),
    "meals": ("Groceries", "Dining"),
    "eating": ("Groceries", "Dining"),
    "grocery": ("Groceries",),
    "supermarket": ("Groceries",),
    "supermarkets": ("Groceries",),
    "coffee": ("Dining",),
    "cafe": ("Dining",),
    "cafes": ("Dining",),
    "restaurant": ("Dining",),
    "restaurants": ("Dining",),
    "takeout": ("Dining",),
    "take-out": ("Dining",),
    "fast food": ("Dining",),
    "eating out": ("Dining",),
    "dining out": ("Dining",),
    "lunch": ("Dining",),
    "dinner": ("Dining",),
    "breakfast": ("Dining",),
    "rent": ("Housing",),
    "mortgage": ("Housing",),
    "apartment": ("Housing",),
    "transit": ("Transport",),
    "bus": ("Transport",),
    "subway": ("Transport",),
    "ttc": ("Transport",),
    "uber": ("Transport",),
    "gas": ("Transport",),
    "fuel": ("Transport",),
    "car": ("Transport",),
    "commute": ("Transport",),
    "transportation": ("Transport",),
    "hydro": ("Utilities",),
    "electricity": ("Utilities",),
    "water": ("Utilities",),
    "internet": ("Utilities",),
    "wifi": ("Utilities",),
    "mobile": ("Phone",),
    "cell": ("Phone",),
    "cellphone": ("Phone",),
    "telecom": ("Phone",),
    "streaming": ("Subscriptions",),
    "subscription": ("Subscriptions",),
    "membership": ("Subscriptions",),
    "memberships": ("Subscriptions",),
    "clothes": ("Shopping",),
    "clothing": ("Shopping",),
    "retail": ("Shopping",),
    "amazon": ("Shopping",),
    "electronics": ("Shopping",),
    "movie": ("Entertainment",),
    "movies": ("Entertainment",),
    "game": ("Entertainment",),
    "games": ("Entertainment",),
    "gaming": ("Entertainment",),
    "concerts": ("Entertainment",),
    "fun": ("Entertainment",),
    "medical": ("Health",),
    "pharmacy": ("Health",),
    "doctor": ("Health",),
    "dental": ("Health",),
    "fitness": ("Health",),
    "gym": ("Health",),
    "tuition": ("Education",),
    "book": ("Education",),
    "books": ("Education",),
    "textbooks": ("Education",),
    "school": ("Education",),
    "haircut": ("Personal",),
    "barber": ("Personal",),
    "beauty": ("Personal",),
    "salon": ("Personal",),
    "personal care": ("Personal",),
    "fee": ("Fees",),
    "bank fee": ("Fees",),
    "bank fees": ("Fees",),
    "salary": ("Income",),
    "pay": ("Income",),
    "paycheque": ("Income",),
    "paycheques": ("Income",),
    "paycheck": ("Income",),
    "wages": ("Income",),
}

_CANONICAL_CATEGORIES = {c.casefold(): c for c in CATEGORIES}


def resolve_category(
    raw: str | None, transactions: list[Transaction]
) -> tuple[tuple[str, ...] | None, str | None, bool]:
    """Map a user/router category phrase to known TaxBuddy categories.

    Returns ``(targets, display_label, is_unknown)``. Umbrella terms like ``food``
    expand to multiple categories; unrecognized terms flag ``is_unknown=True`` so
    Ask Buddy explains what categories exist instead of answering CAD 0.00.
    """
    if raw is None:
        return None, None, False
    cleaned = raw.strip()
    if not cleaned:
        return None, None, False
    key = cleaned.casefold()
    if key in _CANONICAL_CATEGORIES:
        canonical = _CANONICAL_CATEGORIES[key]
        return (canonical,), canonical, False
    if key in CATEGORY_ALIASES:
        targets = CATEGORY_ALIASES[key]
        label = cleaned if len(targets) > 1 else targets[0]
        return targets, label, False
    present = {t.category.casefold(): t.category for t in transactions if t.category}
    if key in present:
        return (present[key],), present[key], False
    singular = key.rstrip("s")
    if singular and singular in _CANONICAL_CATEGORIES:
        canonical = _CANONICAL_CATEGORIES[singular]
        return (canonical,), canonical, False
    if singular and singular in CATEGORY_ALIASES:
        targets = CATEGORY_ALIASES[singular]
        label = cleaned if len(targets) > 1 else targets[0]
        return targets, label, False
    return None, cleaned, True


class PeriodArgs(_Args):
    model_config = ConfigDict(extra="forbid")

    start_date: date | None = Field(None, description="First day, YYYY-MM-DD; omit for all records")
    end_date: date | None = Field(None, description="Last day, YYYY-MM-DD; omit for all records")

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def _placeholder_date_means_open(cls, value: object) -> object:
        """Small models sometimes send "null" or "" instead of omitting an open date bound."""
        if isinstance(value, str) and value.strip().casefold() in PLACEHOLDER_VALUES:
            return None
        return value

    @model_validator(mode="after")
    def _ordered(self) -> PeriodArgs:
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("start_date must be on or before end_date")
        return self


class SpendingArgs(PeriodArgs):
    category: str | None = Field(
        None,
        description=(
            "One category (Groceries, Dining, Transport, Housing, Utilities, Phone, Subscriptions, "
            "Shopping, Entertainment, Health, Education, Personal, Fees, Income) or everyday term like food; "
            "omit for all"
        ),
    )

    @field_validator("category", mode="before")
    @classmethod
    def _placeholder_means_all(cls, value: object) -> object:
        """Small models send "null" or "all" instead of leaving the field out."""
        if isinstance(value, str) and value.strip().casefold() in PLACEHOLDER_VALUES:
            return None
        return value


class NoArgs(_Args):
    pass


class TaxSearchArgs(_Args):
    query: str = Field(min_length=3, max_length=500, description="The tax question to look up")


def _period_text(start: date | None, end: date | None) -> str:
    if start and end:
        return f"from {start.isoformat()} to {end.isoformat()}"
    if start:
        return f"since {start.isoformat()}"
    if end:
        return f"up to {end.isoformat()}"
    return "across all your records"


def _spending_summary(source: TransactionSource, args: SpendingArgs) -> ToolResult:
    all_tx = source.list_transactions()
    period = _period_text(args.start_date, args.end_date)
    targets, label, is_unknown = resolve_category(args.category, all_tx)
    if is_unknown and label is not None:
        overall = summarize(all_tx, args.start_date, args.end_date)
        available = [c.category for c in overall.spending_by_category]
        if available:
            text = (
                f"TaxBuddy doesn't have a '{label}' category. Your spending categories {period} are: "
                f"{', '.join(available)}. Try asking about one of those."
            )
        else:
            text = f"TaxBuddy doesn't have a '{label}' category, and you have no recorded spending {period}."
        return ToolResult(
            data={
                "start": args.start_date.isoformat() if args.start_date else None,
                "end": args.end_date.isoformat() if args.end_date else None,
                "unknown_category": label,
                "available_categories": available,
            },
            summary=text,
            force_template=True,
        )

    filter_arg: str | tuple[str, ...] | None = (
        None if targets is None else (targets[0] if len(targets) == 1 else targets)
    )
    s = summarize(all_tx, args.start_date, args.end_date, filter_arg)
    data = to_jsonable(s)
    if targets:
        # Income and surplus mean nothing for one spending category (the "surplus" would just
        # be minus the spending), so leave them out rather than let the explanation quote them.
        data.pop("surplus", None)
        if not any(same_category(t, INCOME_CATEGORY) for t in targets):
            data.pop("income", None)
    if targets and len(targets) > 1 and label:
        data["category"] = f"{label} ({' & '.join(targets)})"
        data["matched_categories"] = list(targets)
        if s.transaction_count == 0:
            text = f"You have no recorded {' or '.join(targets)} transactions {period}."
        else:
            parts = ", ".join(f"{c.category} {cad(c.amount)}" for c in s.spending_by_category)
            text = (
                f"You spent {cad(s.spending)} on {label.lower()} {period} "
                f"({parts}; {s.transaction_count} transactions)."
            )
        return ToolResult(data=data, summary=text)

    if s.transaction_count == 0:
        what = f"{label} transactions" if label else "transactions"
        text = f"You have no recorded {what} {period}."
    elif label:
        text = f"You spent {cad(s.spending)} on {label} {period} ({s.transaction_count} transactions)."
    else:
        top = ", ".join(f"{c.category} {cad(c.amount)}" for c in s.spending_by_category[:3])
        text = (
            f"{period[0].upper()}{period[1:]}, you earned {cad(s.income)} and spent {cad(s.spending)}, "
            f"a {'surplus' if s.surplus >= 0 else 'deficit'} of {cad(abs(s.surplus))}. "
            f"Top categories: {top}."
        )
    return ToolResult(data=data, summary=text)


def _recurring(source: TransactionSource, _: NoArgs) -> ToolResult:
    payments = find_recurring_payments(source.list_transactions())
    if not payments:
        return ToolResult(data={"payments": []}, summary="I found no recurring payments in your records.")
    lines = "; ".join(
        f"{p.merchant}: {cad(p.typical_amount)} {p.cadence}, next around {p.next_expected_date.isoformat()}"
        for p in payments
    )
    total = sum((p.monthly_cost for p in payments), Decimal("0.00"))
    # Two totals with names that say what they cover, so an answer about subscriptions can't
    # pass off the total that includes rent and bills as the cost of the subscriptions.
    subscriptions = sum(
        (p.monthly_cost for p in payments if same_category(p.category, "Subscriptions")), Decimal("0.00")
    )
    return ToolResult(
        data={
            "payments": to_jsonable(payments),
            "subscriptions_monthly_cost": str(subscriptions),
            "all_regular_payments_monthly_cost": str(total),
        },
        summary=f"Your recurring payments: {lines}. Together they cost about {cad(total)} a month, "
        f"of which subscriptions are {cad(subscriptions)}.",
    )


def _savings(source: TransactionSource, args: PeriodArgs) -> ToolResult:
    plan = suggest_savings(source.list_transactions(), args.start_date, args.end_date)
    if plan is None:
        return ToolResult(data={}, summary="You have no transactions in that period to base suggestions on.")
    ideas = "; ".join(
        f"{s.title} ({cad(s.monthly_amount)} a month)"
        for s in plan.suggestions
        if s.kind in ("reduce_category", "review_subscription")
    )
    potential = cad(plan.potential_monthly_savings)
    text = f"Based on {plan.months:g} month(s) of records, you could save about {potential} a month"
    text += f": {ideas}." if ideas else "."
    return ToolResult(data=to_jsonable(plan), summary=text)


def _tax_search(retriever: Retriever, args: TaxSearchArgs, question: str) -> ToolResult:
    # Search with the agent's rewrite and the user's own words: a rewrite can drop the
    # phrase that identifies the right passage (evaluation failure T3).
    result = retriever.retrieve(args.query, also=[question])
    sources = [
        SourceRef(
            title=m.chunk.title,
            url=m.chunk.url,
            heading=m.chunk.heading,
            snippet=m.chunk.text,
            score=round(m.score, 3),
        )
        for m in result.matches
    ]
    data = {"best_score": round(result.best_score, 3), "threshold": result.threshold}
    if result.no_match:
        return ToolResult(data=data, summary="", no_match=True)
    return ToolResult(
        data=data,
        summary=f"The most relevant official source is “{sources[0].title}”: {sources[0].snippet[:300]}",
        sources=sources,
    )


def build_tools(source: TransactionSource, retriever: Retriever) -> dict[str, Tool]:
    """Create the agent's tools bound to one profile's transactions and the tax index."""
    tools = [
        Tool(
            "spending_summary",
            "Totals of the user's income, spending and surplus or deficit for a date range, "
            "optionally for one spending category. Use for 'how much did I spend/earn', "
            "category totals, and surplus or deficit questions.",
            SpendingArgs,
            lambda args, _question: _spending_summary(source, args),
        ),
        Tool(
            "recurring_payments",
            "Lists the user's subscriptions and other regular payments with their amount, "
            "cadence and next expected date. Use for subscriptions, bills and 'what do I pay "
            "every month'.",
            NoArgs,
            lambda args, _question: _recurring(source, args),
        ),
        Tool(
            "savings_suggestions",
            "Estimates how much the user could save each month and where to cut back, from "
            "their spending. Use for 'how much could I save' and 'where can I cut back'.",
            PeriodArgs,
            lambda args, _question: _savings(source, args),
        ),
        Tool(
            "search_tax_guidance",
            "Searches official Canada Revenue Agency and Government of Ontario pages. Use for "
            "questions about tax slips (T4, T4A, T2202), tuition, scholarships, benefits such "
            "as the Ontario Trillium Benefit, filing a return, newcomers and international students.",
            TaxSearchArgs,
            lambda args, question: _tax_search(retriever, args, question),
        ),
    ]
    return {tool.name: tool for tool in tools}
