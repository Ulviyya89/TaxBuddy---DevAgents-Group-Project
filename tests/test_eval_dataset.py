"""The agent test set's expected answers were worked out by hand from
evaluation/transactions.csv. These tests confirm the engine produces them, so an agent
eval failure points at the agent, not the arithmetic."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from app.finance import find_recurring_payments, load_transactions_csv, suggest_savings, summarize

DATA = load_transactions_csv(Path(__file__).parents[1] / "evaluation" / "transactions.csv")
SEP = (date(2026, 9, 1), date(2026, 9, 30))
OCT = (date(2026, 10, 1), date(2026, 10, 31))
NOV = (date(2026, 11, 1), date(2026, 11, 30))


def test_hand_computed_period_totals():
    assert summarize(DATA, *NOV, category="Groceries").spending == Decimal("50.00")
    assert summarize(DATA, *NOV, category="Transport").spending == Decimal("20.00")
    assert summarize(DATA, *NOV).spending == Decimal("1153.73")
    assert summarize(DATA, *OCT).income == Decimal("2800.00")
    assert summarize(DATA, *OCT, category="Dining").spending == Decimal("68.50")
    assert summarize(DATA, *SEP).surplus == Decimal("1504.47")


def test_transfers_to_savings_are_excluded():
    assert summarize(DATA, *NOV).transfers_excluded == 2


def test_hand_computed_recurring_and_savings():
    payments = {p.merchant: p for p in find_recurring_payments(DATA)}
    assert set(payments) == {"Demo Property Mgmt", "Demo Mobile", "NETFLIX.COM 5521", "SPOTIFY P7E8F9"}
    assert payments["Demo Mobile"].next_expected_date == date(2026, 12, 5)
    # Dining 142.25/3*15% = 7.11; Shopping 89.99/3*15% = 4.50; phone, Netflix, Spotify
    # 45.00 + 16.49 + 11.99; rent is essential and excluded.
    assert suggest_savings(DATA).potential_monthly_savings == Decimal("85.09")
