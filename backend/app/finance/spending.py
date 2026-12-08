"""Spending analysis: income, spending, surplus and category totals for a period."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .models import CENT, INCOME_CATEGORY, Transaction, filter_period, same_category
from .transfers import find_transfer_ids

ZERO = Decimal("0.00")


def is_refund(t: Transaction) -> bool:
    """Money in that is filed under a spending category (e.g. +12.40 in Groceries).

    A refund lowers that category's spending instead of counting as income. Money in
    that is categorized ``Income`` or not categorized yet counts as income.
    """
    return (
        t.amount > 0
        and t.category is not None
        and t.category.strip() != ""
        and not same_category(t.category, INCOME_CATEGORY)
    )


def _spending_effect(t: Transaction) -> Decimal:
    """How much ``t`` adds to spending: an outflow adds, a refund subtracts, income adds nothing."""
    if t.amount < 0:
        return -t.amount
    return -t.amount if is_refund(t) else ZERO


@dataclass(frozen=True)
class CategoryTotal:
    category: str
    amount: Decimal
    count: int


@dataclass(frozen=True)
class PeriodSummary:
    """Totals for one period. Amounts are positive Decimals in CAD."""

    start: date | None
    end: date | None
    category: str | None
    income: Decimal
    spending: Decimal
    surplus: Decimal
    spending_by_category: list[CategoryTotal]
    transaction_count: int
    transfers_excluded: int


@dataclass(frozen=True)
class MonthTotal:
    month: str  # YYYY-MM
    income: Decimal
    spending: Decimal
    surplus: Decimal


def summarize(
    transactions: Iterable[Transaction],
    start: date | None = None,
    end: date | None = None,
    category: str | Iterable[str] | None = None,
) -> PeriodSummary:
    """Compute income, spending and surplus for a period, optionally for one or more categories.

    Transfers between the user's own accounts (see :func:`find_transfer_ids`) are
    excluded from every total. Transfer detection runs on all transactions given, so
    a pair that straddles the period boundary is still recognized.

    Args:
        transactions: the profile's transactions (any order).
        start, end: inclusive date bounds; ``None`` leaves that side open.
        category: if given, only transactions in this category (or categories), case-insensitive.
    """
    items = list(transactions)
    transfer_ids = find_transfer_ids(items)
    in_period = filter_period(items, start, end)
    category_label: str | None = None
    if category is not None:
        if isinstance(category, str):
            wanted = (category,)
            category_label = category
        else:
            wanted = tuple(category)
            category_label = ", ".join(wanted)
        in_period = [t for t in in_period if any(same_category(t.category, c) for c in wanted)]
    counted = [t for t in in_period if t.id not in transfer_ids]

    income = sum((t.amount for t in counted if t.amount > 0 and not is_refund(t)), ZERO)
    spending = sum((_spending_effect(t) for t in counted), ZERO)

    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    counts: dict[str, int] = defaultdict(int)
    for t in counted:
        if t.amount < 0 or is_refund(t):
            totals[t.category_label] += _spending_effect(t)
            counts[t.category_label] += 1
    by_category = sorted(
        (CategoryTotal(name, amount.quantize(CENT), counts[name]) for name, amount in totals.items()),
        key=lambda c: (-c.amount, c.category),
    )
    return PeriodSummary(
        start=start,
        end=end,
        category=category_label,
        income=income.quantize(CENT),
        spending=spending.quantize(CENT),
        surplus=(income - spending).quantize(CENT),
        spending_by_category=by_category,
        transaction_count=len(counted),
        transfers_excluded=len(in_period) - len(counted),
    )


def monthly_totals(transactions: Iterable[Transaction]) -> list[MonthTotal]:
    """Income, spending and surplus per calendar month, oldest first, transfers excluded."""
    items = list(transactions)
    transfer_ids = find_transfer_ids(items)
    income: dict[str, Decimal] = defaultdict(lambda: ZERO)
    spending: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for t in items:
        if t.id in transfer_ids:
            continue
        month = t.date.strftime("%Y-%m")
        if t.amount > 0 and not is_refund(t):
            income[month] += t.amount
        else:
            spending[month] += _spending_effect(t)
    months = sorted(set(income) | set(spending))
    return [
        MonthTotal(
            month=m,
            income=income[m].quantize(CENT),
            spending=spending[m].quantize(CENT),
            surplus=(income[m] - spending[m]).quantize(CENT),
        )
        for m in months
    ]
