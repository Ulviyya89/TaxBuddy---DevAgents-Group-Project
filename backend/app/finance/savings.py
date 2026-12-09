"""Rule-based savings recommendations, computed from a profile's transactions."""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .models import CENT, Transaction, filter_period
from .recurring import find_recurring_payments, merchant_name
from .spending import ZERO, summarize

# Categories where cutting back is a matter of choice. Compared case-insensitively.
DISCRETIONARY_CATEGORIES = frozenset(
    {"dining", "restaurants", "takeout", "coffee", "entertainment", "shopping", "clothing"}
)
# Recurring payments in these categories are needs, never suggested as cuts.
ESSENTIAL_CATEGORIES = frozenset(
    {
        "housing",
        "rent",
        "utilities",
        "insurance",
        "loan",
        "debt",
        "tuition",
        "education",
        "health",
        "groceries",
        "transport",
        "childcare",
    }
)
REDUCTION_RATE = Decimal("0.15")  # suggest trimming discretionary spending by 15%


@dataclass(frozen=True)
class SavingsSuggestion:
    kind: str  # reduce_category | review_subscription | save_surplus | deficit_warning
    title: str
    monthly_amount: Decimal
    detail: str


@dataclass(frozen=True)
class SavingsPlan:
    start: date
    end: date
    months: float  # length of the period, to one decimal (3 or 1.2)
    average_monthly_income: Decimal
    average_monthly_spending: Decimal
    average_monthly_surplus: Decimal
    potential_monthly_savings: Decimal
    suggestions: list[SavingsSuggestion]


def months_spanned(start: date, end: date) -> Decimal:
    """Length of [start, end] in months; a partial month counts by its share of days.

    Sep 1 to Nov 30 is exactly 3; Sep 1 to Oct 7 is 1 + 7/31. Returns 0 if end < start.
    """
    total = Decimal(0)
    day = start
    while day <= end:
        days_in_month = calendar.monthrange(day.year, day.month)[1]
        month_end = date(day.year, day.month, days_in_month)
        total += Decimal((min(end, month_end) - day).days + 1) / Decimal(days_in_month)
        day = month_end + timedelta(days=1)
    return total


def suggest_savings(
    transactions: Iterable[Transaction], start: date | None = None, end: date | None = None
) -> SavingsPlan | None:
    """Build savings suggestions from spending in [start, end].

    Rules, all computed in Python so the numbers are exact:

    * **reduce_category** — for each discretionary category, 15% of its average
      monthly spending.
    * **review_subscription** — each recurring payment still active in the period, at
      its monthly cost, unless its category is essential (rent, utilities, …) or
      discretionary (already covered above, so it isn't counted twice).
    * **save_surplus** / **deficit_warning** — the average monthly surplus or deficit.

    ``potential_monthly_savings`` adds the first two kinds only; a surplus is money
    already left over, not a saving. Bounds default to the first and last transaction
    dates. Returns ``None`` when there are no transactions in the period.
    """
    items = list(transactions)
    in_period = filter_period(items, start, end)
    if not in_period:
        return None
    start = start or min(t.date for t in in_period)
    end = end or max(t.date for t in in_period)
    months = months_spanned(start, end)
    summary = summarize(items, start, end)
    per_month = months  # exact, so averages aren't skewed by rounding

    suggestions: list[SavingsSuggestion] = []
    for total in summary.spending_by_category:
        if total.category.casefold() in DISCRETIONARY_CATEGORIES:
            average = total.amount / per_month
            saving = (average * REDUCTION_RATE).quantize(CENT)
            if saving > ZERO:
                suggestions.append(
                    SavingsSuggestion(
                        kind="reduce_category",
                        title=f"Spend 15% less on {total.category}",
                        monthly_amount=saving,
                        detail=f"You spent an average of CAD {average.quantize(CENT)} a month "
                        f"on {total.category}.",
                    )
                )

    for payment in find_recurring_payments(items):
        active = start <= payment.last_date <= end
        category = payment.category.casefold()
        if active and category not in DISCRETIONARY_CATEGORIES | ESSENTIAL_CATEGORIES:
            suggestions.append(
                SavingsSuggestion(
                    kind="review_subscription",
                    title=f"Review the {payment.cadence} payment to {merchant_name(payment.merchant)}",
                    monthly_amount=payment.monthly_cost,
                    detail=f"CAD {payment.typical_amount} charged {payment.cadence}; "
                    "cancel it if you no longer use it.",
                )
            )

    potential = sum((s.monthly_amount for s in suggestions), ZERO).quantize(CENT)
    average_surplus = (summary.surplus / per_month).quantize(CENT)
    if average_surplus > ZERO:
        suggestions.append(
            SavingsSuggestion(
                kind="save_surplus",
                title="Move your monthly surplus to savings",
                monthly_amount=average_surplus,
                detail="On average you had this much left over each month.",
            )
        )
    elif average_surplus < ZERO:
        suggestions.append(
            SavingsSuggestion(
                kind="deficit_warning",
                title="You spent more than you earned",
                monthly_amount=-average_surplus,
                detail="On average your spending exceeded your income by this much a month.",
            )
        )

    return SavingsPlan(
        start=start,
        end=end,
        months=float(months.quantize(Decimal("0.1"))),
        average_monthly_income=(summary.income / per_month).quantize(CENT),
        average_monthly_spending=(summary.spending / per_month).quantize(CENT),
        average_monthly_surplus=average_surplus,
        potential_monthly_savings=potential,
        suggestions=suggestions,
    )
