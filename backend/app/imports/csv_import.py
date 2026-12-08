"""Clean a bank CSV export into transactions, then store it without duplicates.

Canadian bank exports differ: the date may be ``2026-11-03``, ``11/03/2026`` or
``03 Nov 2026``; money may be one signed ``Amount`` column or separate
``Debit``/``Credit`` (``Withdrawal``/``Deposit``) columns, with ``$``, thousands
separators, ``(12.00)`` or ``12.00 DR``. :func:`parse_bank_csv` detects the layout from
the header, converts every row to the engine's sign convention (negative = money out),
and reports each row it can't read instead of failing the whole file.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.categories import CATEGORIES
from app.db.models import Account, ImportBatch, TransactionRecord
from app.finance.models import to_money

MAX_BYTES = 2_000_000
MAX_ROWS = 10_000

COLUMN_ALIASES = {
    "date": ("date", "transaction date", "posted date", "posting date", "trans date", "value date"),
    "description": (
        "description",
        "details",
        "merchant",
        "payee",
        "memo",
        "transaction",
        "name",
        "narrative",
    ),
    "amount": ("amount", "amount (cad)", "cad amount", "transaction amount", "cad$"),
    "debit": ("debit", "withdrawal", "withdrawals", "money out", "debit amount", "paid out"),
    "credit": ("credit", "deposit", "deposits", "money in", "credit amount", "paid in"),
    "category": ("category",),
}
DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%d %b %Y", "%b %d, %Y", "%d-%b-%Y", "%Y%m%d")


class CsvFileError(ValueError):
    """The file as a whole can't be imported (wrong type, no header, missing columns)."""


@dataclass(frozen=True)
class RowError:
    line: int
    message: str


@dataclass(frozen=True)
class ParsedRow:
    line: int
    date: date
    description: str
    amount: Decimal
    category: str | None = None


@dataclass
class ParsedFile:
    rows: list[ParsedRow] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)
    date_format: str = ""
    columns: dict[str, str] = field(default_factory=dict)  # role -> header as written


def _clean_header(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").replace("﻿", "")).strip().casefold()


def _map_columns(fieldnames: list[str]) -> dict[str, str]:
    cleaned = {_clean_header(f): f for f in fieldnames if f}
    found = {}
    for role, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in cleaned:
                found[role] = cleaned[alias]
                break
    if "date" not in found:
        raise CsvFileError("No date column found. Name it 'Date', 'Transaction Date' or 'Posted Date'.")
    if "description" not in found:
        raise CsvFileError("No description column found. Name it 'Description', 'Details' or 'Merchant'.")
    if "amount" not in found and not ("debit" in found or "credit" in found):
        raise CsvFileError("No amount column found. Use 'Amount', or 'Debit' and 'Credit' columns.")
    return found


def parse_money(raw: str) -> Decimal | None:
    """Parse a bank amount; ``None`` for an empty cell.

    Handles ``$1,234.56``, ``-12.00``, ``(12.00)`` and ``12.00 DR``/``CR``.

    Raises:
        ValueError: if the cell is not empty and not a number.
    """
    text = (raw or "").strip().replace("$", "").replace("CAD", "").replace(" ", "")
    if not text:
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative, text = True, text[1:-1]
    upper = text.upper()
    if upper.endswith("DR"):
        negative, text = True, text[:-2]
    elif upper.endswith("CR"):
        text = text[:-2]
    amount = to_money(text)
    return -abs(amount) if negative else amount


def _detect_date_format(values: list[str]) -> str:
    """The first format that reads every non-empty date cell (so 03/11 is never mixed)."""
    samples = [v.strip() for v in values if v and v.strip()]
    for fmt in DATE_FORMATS:
        try:
            for value in samples:
                datetime.strptime(value, fmt)
        except ValueError:
            continue
        return fmt

    # No single format fits every row: use the one that fits most, and report the rest.
    def fits(fmt: str) -> int:
        count = 0
        for value in samples:
            try:
                datetime.strptime(value, fmt)
                count += 1
            except ValueError:
                pass
        return count

    return max(DATE_FORMATS, key=fits)


def parse_bank_csv(content: bytes) -> ParsedFile:
    """Read a bank CSV export into cleaned rows plus per-row errors.

    Raises:
        CsvFileError: if the file is empty, too large, not text, or lacks a date,
            description or amount column.
    """
    if not content.strip():
        raise CsvFileError("The file is empty.")
    if len(content) > MAX_BYTES:
        raise CsvFileError("The file is larger than 2 MB. Split it into smaller statements.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    if "\x00" in text:
        raise CsvFileError("This doesn't look like a CSV file.")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    columns = _map_columns(reader.fieldnames or [])
    raw_rows = list(reader)
    if len(raw_rows) > MAX_ROWS:
        raise CsvFileError(f"The file has more than {MAX_ROWS:,} rows. Split it into smaller statements.")

    result = ParsedFile(columns=columns)
    result.date_format = _detect_date_format([r.get(columns["date"]) or "" for r in raw_rows])
    for line, row in enumerate(raw_rows, start=2):
        if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
            continue  # blank line
        try:
            result.rows.append(_parse_row(line, row, columns, result.date_format))
        except ValueError as exc:
            result.errors.append(RowError(line, str(exc)))
    return result


def _parse_row(line: int, row: dict[str, str], columns: dict[str, str], date_format: str) -> ParsedRow:
    raw_date = (row.get(columns["date"]) or "").strip()
    try:
        when = datetime.strptime(raw_date, date_format).date()
    except ValueError:
        raise ValueError(f"unreadable date {raw_date!r}") from None
    description = re.sub(r"\s+", " ", row.get(columns["description"]) or "").strip()
    if not description:
        raise ValueError("missing description")
    if "amount" in columns:
        amount = parse_money(row.get(columns["amount"]) or "")
    else:
        debit = parse_money(row.get(columns.get("debit", ""), "") or "")
        credit = parse_money(row.get(columns.get("credit", ""), "") or "")
        if debit and credit:
            raise ValueError("both debit and credit are filled in")
        amount = -abs(debit) if debit else (abs(credit) if credit is not None else None)
    if amount is None:
        raise ValueError("missing amount")
    if amount == 0:
        raise ValueError("amount is zero")
    category = None
    if "category" in columns:
        raw_cat = (row.get(columns["category"]) or "").strip()
        if raw_cat:
            # Accept known categories in canonical casing; unknown bank labels fall through to the classifier.
            category = next((c for c in CATEGORIES if c.casefold() == raw_cat.casefold()), None)
    return ParsedRow(line, when, description[:255], amount, category)


def fingerprint(when: date, amount: Decimal, description: str, occurrence: int) -> str:
    """Stable identity of a bank row. ``occurrence`` separates genuine repeats in one file
    (two identical coffees on the same day) while a re-imported file maps onto itself."""
    key = f"{when.isoformat()}|{amount}|{' '.join(description.casefold().split())}|{occurrence}"
    return hashlib.sha256(key.encode()).hexdigest()[:64]


@dataclass(frozen=True)
class Categorization:
    category: str | None
    confidence: float | None
    needs_review: bool
    source: str  # "model" or "import"


class Categorizer(Protocol):
    """Suggests a category for a transaction the bank file didn't categorize."""

    def categorize(self, description: str, amount: Decimal) -> Categorization: ...


class NoCategorizer:
    """Leaves uncategorized rows for the user to review (used when no model is loaded)."""

    def categorize(self, description: str, amount: Decimal) -> Categorization:
        return Categorization(None, None, True, "model")


@dataclass(frozen=True)
class ImportReport:
    batch_id: int
    filename: str
    rows_total: int
    imported: int
    duplicates: int
    errors: list[RowError]
    needs_review: int
    date_format: str
    columns: dict[str, str]


def import_rows(
    session: Session,
    account: Account,
    parsed: ParsedFile,
    filename: str,
    categorizer: Categorizer | None = None,
) -> ImportReport:
    """Store parsed rows in ``account``, skipping rows already stored (by fingerprint).

    Rows without a category from the file get one from ``categorizer``; a low-confidence
    suggestion is stored with ``needs_review=True`` so the user confirms it.
    """
    categorizer = categorizer or NoCategorizer()
    existing = set(
        session.scalars(
            select(TransactionRecord.fingerprint).where(TransactionRecord.account_id == account.id)
        )
    )
    batch = ImportBatch(account_id=account.id, filename=filename[:255])
    session.add(batch)
    session.flush()

    seen: Counter[tuple] = Counter()
    imported = duplicates = review = 0
    for row in parsed.rows:
        key = (row.date, row.amount, " ".join(row.description.casefold().split()))
        row_print = fingerprint(row.date, row.amount, row.description, seen[key])
        seen[key] += 1
        if row_print in existing:
            duplicates += 1
            continue
        existing.add(row_print)
        if row.category:
            result = Categorization(row.category, None, False, "import")
        else:
            result = categorizer.categorize(row.description, row.amount)
        review += result.needs_review
        session.add(
            TransactionRecord(
                account_id=account.id,
                date=row.date,
                description=row.description,
                amount=row.amount,
                category=result.category,
                category_source=result.source,
                confidence=result.confidence,
                needs_review=result.needs_review,
                fingerprint=row_print,
                import_batch_id=batch.id,
            )
        )
        imported += 1

    batch.rows_total = len(parsed.rows) + len(parsed.errors)
    batch.rows_imported, batch.rows_duplicate, batch.rows_error = imported, duplicates, len(parsed.errors)
    session.commit()
    return ImportReport(
        batch_id=batch.id,
        filename=batch.filename,
        rows_total=batch.rows_total,
        imported=imported,
        duplicates=duplicates,
        errors=parsed.errors,
        needs_review=review,
        date_format=parsed.date_format,
        columns=parsed.columns,
    )
