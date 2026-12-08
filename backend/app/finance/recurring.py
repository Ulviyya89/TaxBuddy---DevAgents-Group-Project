"""Detect recurring payments (subscriptions, rent, phone bills) from outflows."""

from __future__ import annotations

import calendar
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from statistics import median

from .models import CENT, Transaction
from .transfers import find_transfer_ids

# cadence: (min gap days, max gap days, months per occurrence for monthly cost)
CADENCES: dict[str, tuple[int, int, Decimal]] = {
    "weekly": (6, 8, Decimal(12) / Decimal(52)),
    "biweekly": (13, 16, Decimal(12) / Decimal(26)),
    "monthly": (27, 33, Decimal(1)),
    "yearly": (358, 372, Decimal(12)),
}
MIN_OCCURRENCES = 3
AMOUNT_TOLERANCE = Decimal("0.10")  # each amount within 10% of the typical amount


@dataclass(frozen=True)
class RecurringPayment:
    merchant: str
    cadence: str
    typical_amount: Decimal
    monthly_cost: Decimal
    occurrences: int
    last_date: date
    next_expected_date: date
    category: str


def normalize_merchant(description: str) -> str:
    """Reduce a bank description to a merchant key: lowercase words, no reference codes.

    Words containing a digit are reference codes and are dropped, then symbols become
    spaces: ``"NETFLIX.COM 8473*22"`` → ``"netflix com"``, ``"SPOTIFY P1A2B3"`` →
    ``"spotify"``.
    """
    words = [w for w in description.casefold().split() if not any(ch.isdigit() for ch in w)]
    text = re.sub(r"[^a-z ]+", " ", " ".join(words))
    return re.sub(r"\s+", " ", text).strip()


def merchant_name(description: str) -> str:
    """A description for display, without reference codes: ``NETFLIX.COM 5521`` → ``NETFLIX.COM``."""
    return " ".join(w for w in description.split() if not any(ch.isdigit() for ch in w)) or description


def _add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _next_date(last: date, cadence: str) -> date:
    if cadence == "monthly":
        return _add_months(last, 1)
    if cadence == "yearly":
        return _add_months(last, 12)
    return last + timedelta(days=7 if cadence == "weekly" else 14)


def _cadence_for(gaps: list[int]) -> str | None:
    for name, (low, high, _) in CADENCES.items():
        if all(low <= gap <= high for gap in gaps):
            return name
    return None


def find_recurring_payments(
    transactions: Iterable[Transaction], min_occurrences: int = MIN_OCCURRENCES
) -> list[RecurringPayment]:
    """Find outflows that repeat on a regular schedule with a stable amount.

    A merchant counts as recurring when it has at least ``min_occurrences`` outflows,
    every gap between them fits one cadence window (weekly, biweekly, monthly or
    yearly), and every amount is within 10% of the median amount. Transfers between
    the user's own accounts are ignored. Results are sorted by monthly cost, highest
    first.
    """
    items = list(transactions)
    transfer_ids = find_transfer_ids(items)
    groups: dict[str, list[Transaction]] = defaultdict(list)
    for t in items:
        if t.amount < 0 and t.id not in transfer_ids:
            key = normalize_merchant(t.description)
            if key:
                groups[key].append(t)

    found = []
    for group in groups.values():
        if len(group) < min_occurrences:
            continue
        group.sort(key=lambda t: t.date)
        gaps = [(b.date - a.date).days for a, b in pairwise(group)]
        cadence = _cadence_for(gaps)
        if cadence is None:
            continue
        amounts = [-t.amount for t in group]
        typical = Decimal(median(amounts)).quantize(CENT)
        if any(abs(a - typical) > typical * AMOUNT_TOLERANCE for a in amounts):
            continue
        last = group[-1]
        found.append(
            RecurringPayment(
                merchant=last.description,
                cadence=cadence,
                typical_amount=typical,
                monthly_cost=(typical / CADENCES[cadence][2]).quantize(CENT),
                occurrences=len(group),
                last_date=last.date,
                next_expected_date=_next_date(last.date, cadence),
                category=last.category_label,
            )
        )
    return sorted(found, key=lambda r: (-r.monthly_cost, r.merchant))
