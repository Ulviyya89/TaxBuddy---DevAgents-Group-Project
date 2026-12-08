"""Transaction model, money helpers and transaction sources for the calculation engine.

Sign convention: ``Transaction.amount`` is signed. Negative means money out of the
account (spending, transfers out); positive means money in (income, refunds,
transfers in). Loaders that read another layout must convert to this one.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Protocol

CENT = Decimal("0.01")
UNCATEGORIZED = "Uncategorized"
TRANSFER_CATEGORY = "Transfer"
INCOME_CATEGORY = "Income"


def to_money(value: object) -> Decimal:
    """Convert a number or numeric string to a Decimal rounded to cents.

    Raises:
        ValueError: if the value is not a finite number.
    """
    try:
        amount = Decimal(str(value).replace(",", "").strip())
    except InvalidOperation as exc:
        raise ValueError(f"not a valid amount: {value!r}") from exc
    if not amount.is_finite():
        raise ValueError(f"not a valid amount: {value!r}")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Transaction:
    """One dated money movement in a synthetic profile."""

    id: str
    date: date
    description: str
    amount: Decimal
    category: str | None = None
    account: str = "chequing"

    @property
    def is_outflow(self) -> bool:
        return self.amount < 0

    @property
    def category_label(self) -> str:
        return self.category.strip() if self.category and self.category.strip() else UNCATEGORIZED


def same_category(a: str | None, b: str | None) -> bool:
    """Compare category names case- and whitespace-insensitively."""
    return (a or "").strip().casefold() == (b or "").strip().casefold()


def filter_period(
    transactions: Iterable[Transaction], start: date | None = None, end: date | None = None
) -> list[Transaction]:
    """Return transactions dated within [start, end]; a missing bound is open."""
    return [t for t in transactions if (start is None or t.date >= start) and (end is None or t.date <= end)]


class TransactionSource(Protocol):
    """Where the engine reads a profile's transactions from.

    The backend implements this over PostgreSQL; tests and the evaluation use
    :class:`InMemoryTransactionSource`.
    """

    def list_transactions(self) -> list[Transaction]: ...


class InMemoryTransactionSource:
    """A fixed list of transactions, for tests, evaluation and the CSV demo."""

    def __init__(self, transactions: Iterable[Transaction]):
        self._transactions = sorted(transactions, key=lambda t: (t.date, t.id))

    def list_transactions(self) -> list[Transaction]:
        return list(self._transactions)


REQUIRED_COLUMNS = ("date", "description", "amount")


def load_transactions_csv(path: str | Path) -> list[Transaction]:
    """Read transactions from a CSV in the engine's layout.

    Columns: ``date`` (YYYY-MM-DD), ``description``, ``amount`` (signed, negative =
    money out) are required; ``id``, ``category`` and ``account`` are optional.

    Raises:
        ValueError: naming the first bad row, if a required column is missing or a
            row has an invalid date or amount. Nothing is returned in that case.
    """
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing required column(s): {', '.join(missing)}")
        transactions = []
        for line_number, row in enumerate(reader, start=2):
            try:
                transactions.append(
                    Transaction(
                        id=(row.get("id") or f"row-{line_number}").strip(),
                        date=date.fromisoformat(row["date"].strip()),
                        description=row["description"].strip(),
                        amount=to_money(row["amount"]),
                        category=(row.get("category") or "").strip() or None,
                        account=(row.get("account") or "chequing").strip(),
                    )
                )
            except ValueError as exc:
                raise ValueError(f"{path}, line {line_number}: {exc}") from exc
    return transactions
