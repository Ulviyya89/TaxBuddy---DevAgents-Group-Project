"""Bank CSV import: layouts, cleaning, per-row errors and duplicate detection."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.db.models import Account, TransactionRecord
from app.imports.csv_import import Categorization, CsvFileError, import_rows, parse_bank_csv, parse_money

# The QA checklist's shared sample: groceries CAD 50.00 and transport CAD 10.00.
QA_CSV = b"Date,Description,Amount\n2026-11-03,Demo Fresh Market,-50.00\n2026-11-04,Demo Bus Fare,-10.00\n"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("-12.50", "-12.50"), ("$1,234.56", "1234.56"), ("(12.00)", "-12.00"), ("12.00 DR", "-12.00"),
     ("45.10CR", "45.10"), ("", None)],
)  # fmt: skip
def test_parse_money_handles_bank_formats(raw, expected):
    assert parse_money(raw) == (Decimal(expected) if expected else None)


def test_cents_survive_import():
    parsed = parse_bank_csv(QA_CSV)
    assert [r.amount for r in parsed.rows] == [Decimal("-50.00"), Decimal("-10.00")]
    assert sum(r.amount for r in parsed.rows) == Decimal("-60.00")


def test_debit_credit_columns_and_us_dates_are_converted():
    content = (
        b"Transaction Date,Details,Withdrawal,Deposit\n"
        b"11/28/2026,PAYROLL,,1400.00\n"
        b"11/29/2026,LOBLAWS,58.12,\n"
    )
    parsed = parse_bank_csv(content)
    assert parsed.date_format == "%m/%d/%Y"
    assert [(r.date.isoformat(), r.amount) for r in parsed.rows] == [
        ("2026-11-28", Decimal("1400.00")),
        ("2026-11-29", Decimal("-58.12")),
    ]


def test_bad_rows_are_reported_by_line_and_the_rest_imported():
    content = (
        b"Date,Description,Amount\n"
        b"2026-11-01,Rent,-950\n"
        b"not a date,Coffee,-3\n"
        b"2026-11-02,,-4\n"
        b"2026-11-03,Tea,abc\n"
    )
    parsed = parse_bank_csv(content)
    assert len(parsed.rows) == 1
    assert [(e.line, e.message) for e in parsed.errors] == [
        (3, "unreadable date 'not a date'"),
        (4, "missing description"),
        (5, "not a valid amount: 'abc'"),
    ]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"", "empty"),
        (b"When,What\n2026-11-01,x\n", "date column"),
        (b"Date,Amount\n2026-11-01,1\n", "description"),
    ],
)
def test_unusable_files_are_rejected_with_a_reason(content, message):
    with pytest.raises(CsvFileError, match=message):
        parse_bank_csv(content)


class FixedCategorizer:
    def categorize(self, description, amount):
        return Categorization("Groceries", 0.2, True, "model")


def test_reimport_skips_duplicates_but_keeps_genuine_repeats(db_session):
    account = Account(profile_id=1, name="Chequing", kind="chequing")
    from app.db.source import get_profile

    get_profile(db_session)
    db_session.add(account)
    db_session.commit()
    content = QA_CSV + b"2026-11-04,Demo Bus Fare,-10.00\n"  # a second identical fare that day is real

    first = import_rows(db_session, account, parse_bank_csv(content), "nov.csv", FixedCategorizer())
    again = import_rows(db_session, account, parse_bank_csv(content), "nov.csv", FixedCategorizer())

    assert (first.imported, first.duplicates, first.needs_review) == (3, 0, 3)
    assert (again.imported, again.duplicates) == (0, 3)
    stored = db_session.query(TransactionRecord).all()
    assert len(stored) == 3 and all(t.needs_review and t.category_source == "model" for t in stored)


def test_import_endpoint_categorizes_and_flags_uncertain_rows(api):
    account = api.post("/accounts", json={"name": "Chequing", "kind": "chequing"}).json()
    files = {"file": ("nov.csv", b"Date,Description,Amount\n2026-11-03,LOBLAWS #1032 TORONTO ON,-50.00\n"
                                 b"2026-11-04,PAYPAL *ETSY HANDMADE,-36.40\n", "text/csv")}  # fmt: skip
    report = api.post("/transactions/import", data={"account_id": account["id"]}, files=files).json()
    assert (report["imported"], report["needs_review"]) == (2, 1)
    review = api.get("/transactions", params={"needs_review": True}).json()
    assert [t["description"] for t in review["items"]] == ["PAYPAL *ETSY HANDMADE"]


def test_import_endpoint_rejects_non_csv_and_unknown_account(api):
    account = api.post("/accounts", json={"name": "Chequing", "kind": "chequing"}).json()
    wrong_type = api.post("/transactions/import", data={"account_id": account["id"]},
                          files={"file": ("statement.pdf", b"%PDF", "application/pdf")})  # fmt: skip
    assert wrong_type.status_code == 415
    missing = api.post(
        "/transactions/import", data={"account_id": 999}, files={"file": ("a.csv", QA_CSV, "text/csv")}
    )
    assert missing.status_code == 404


def test_csv_category_canonicalizes_known_and_ignores_unknown_long_values():
    long_unknown = "X" * 80
    content = (
        f"Date,Description,Amount,Category\n"
        f"2026-11-03,Demo Fresh Market,-20.00,groceries\n"
        f"2026-11-04,Unknown Shop,-15.00,{long_unknown}\n"
    ).encode()
    parsed = parse_bank_csv(content)
    assert [r.category for r in parsed.rows] == ["Groceries", None]
