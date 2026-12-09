"""Calculation engine tests. The QA sample purchases come from
TaxBuddy-Documentation/qa/TEST_CHECKLIST.md, so manual and automated checks agree."""

from datetime import date
from decimal import Decimal

import pytest

from app.finance import (
    Transaction,
    find_recurring_payments,
    find_transfer_ids,
    load_transactions_csv,
    monthly_totals,
    suggest_savings,
    summarize,
)


def tx(id, day, desc, amount, category=None, account="chequing"):
    return Transaction(id, date.fromisoformat(day), desc, Decimal(amount), category, account)


QA_SAMPLE = [
    tx("1", "2026-11-03", "Demo Fresh Market", "-32.40", "Groceries"),
    tx("2", "2026-11-10", "Demo Corner Grocery", "-17.60", "Groceries"),
    tx("3", "2026-11-11", "Demo Bus Fare", "-10.00", "Transport"),
]


def test_qa_sample_grocery_and_total_spending():
    nov = dict(start=date(2026, 11, 1), end=date(2026, 11, 30))
    assert summarize(QA_SAMPLE, **nov, category="groceries").spending == Decimal("50.00")
    total = summarize(QA_SAMPLE, **nov)
    assert total.spending == Decimal("60.00")
    assert [(c.category, c.amount) for c in total.spending_by_category] == [
        ("Groceries", Decimal("50.00")),
        ("Transport", Decimal("10.00")),
    ]


def test_period_bounds_are_inclusive_and_exclude_other_months():
    data = QA_SAMPLE + [tx("4", "2026-10-31", "Demo Fresh Market", "-99.99", "Groceries")]
    assert summarize(data, date(2026, 11, 3), date(2026, 11, 10)).spending == Decimal("50.00")


def test_transfer_between_own_accounts_is_not_spending_or_income():
    data = [
        tx("pay", "2026-11-01", "Payroll", "1500.00", "Income"),
        tx("out", "2026-11-02", "To savings", "-200.00", None, "chequing"),
        tx("in", "2026-11-03", "From chequing", "200.00", None, "savings"),
        tx("rent", "2026-11-01", "Rent", "-900.00", "Housing"),
    ]
    assert find_transfer_ids(data) == {"out", "in"}
    s = summarize(data)
    assert (s.income, s.spending, s.surplus) == (Decimal("1500.00"), Decimal("900.00"), Decimal("600.00"))
    assert s.transfers_excluded == 2


def test_payment_to_another_person_is_spending_not_a_transfer():
    data = [tx("e", "2026-11-02", "E-transfer to friend", "-40.00", None, "chequing")]
    assert find_transfer_ids(data) == set()
    assert summarize(data).spending == Decimal("40.00")


def test_one_sided_transfer_label_still_pairs_and_excludes_opposite_leg():
    data = [
        tx("out", "2026-11-02", "Online transfer to savings", "-200.00", "Transfer", "chequing"),
        tx("in", "2026-11-02", "Deposit from chequing", "200.00", "Income", "savings"),
        tx("groc", "2026-11-02", "Loblaws", "-200.00", "Groceries", "chequing"),
    ]
    assert find_transfer_ids(data) == {"out", "in"}
    s = summarize(data)
    assert (s.income, s.spending, s.transfers_excluded) == (Decimal("0.00"), Decimal("200.00"), 2)


def test_monthly_subscription_is_detected_with_next_date():
    data = [
        tx(f"n{i}", day, f"NETFLIX.COM {i}83", "-16.49", "Subscriptions")
        for i, day in enumerate(["2026-08-15", "2026-09-15", "2026-10-15", "2026-11-15"])
    ] + [tx("g", "2026-11-20", "Demo Fresh Market", "-32.40", "Groceries")]
    [found] = find_recurring_payments(data)
    assert found.cadence == "monthly"
    assert found.typical_amount == Decimal("16.49")
    assert found.next_expected_date == date(2026, 12, 15)


def test_reference_codes_do_not_split_a_merchant():
    data = [
        tx(f"s{i}", day, f"SPOTIFY P{i}A{i}B", "-11.99", "Subscriptions")
        for i, day in enumerate(["2026-09-20", "2026-10-20", "2026-11-20"])
    ]
    [found] = find_recurring_payments(data)
    assert found.cadence == "monthly"


def test_irregular_or_varying_payments_are_not_recurring():
    irregular = [tx(f"i{d}", d, "Demo Cafe", "-5.00") for d in ["2026-11-01", "2026-11-04", "2026-11-20"]]
    varying = [
        tx(f"v{d}", d, "Demo Hydro", amt)
        for d, amt in [("2026-09-01", "-40.00"), ("2026-10-01", "-80.00"), ("2026-11-01", "-41.00")]
    ]
    assert find_recurring_payments(irregular + varying) == []


def test_savings_plan_counts_discretionary_cuts_and_subscriptions_once():
    data = (
        [
            tx("pay9", "2026-09-30", "Payroll", "2000.00", "Income"),
            tx("pay10", "2026-10-30", "Payroll", "2000.00", "Income"),
            tx("d9", "2026-09-10", "Demo Bistro", "-100.00", "Dining"),
            tx("d10", "2026-10-10", "Demo Bistro", "-100.00", "Dining"),
        ]
        + [tx(f"p{m}", f"2026-{m}-05", "Demo Mobile", "-50.00", "Phone") for m in ("08", "09", "10")]
        + [tx(f"r{m}", f"2026-{m}-01", "Demo Rent", "-900.00", "Housing") for m in ("08", "09", "10")]
        + [tx(f"e{m}", f"2026-{m}-15", "Demo College", "-200.00", "Education") for m in ("08", "09", "10")]
    )
    plan = suggest_savings(data, date(2026, 9, 1), date(2026, 10, 31))
    kinds = {s.kind: s.monthly_amount for s in plan.suggestions}
    assert plan.months == 2
    assert kinds["reduce_category"] == Decimal("15.00")  # 15% of 100.00 a month
    assert kinds["review_subscription"] == Decimal("50.00")
    assert plan.potential_monthly_savings == Decimal("65.00")
    assert kinds["save_surplus"] == Decimal("750.00")  # (4000 - 200 - 100 - 1800 - 400) / 2
    # Essentials (rent, college/education) are never suggested as cuts.
    assert not any("Rent" in s.title or "College" in s.title for s in plan.suggestions)


def test_savings_plan_is_none_without_transactions():
    assert suggest_savings([], date(2026, 1, 1), date(2026, 1, 31)) is None


def test_monthly_totals_by_calendar_month():
    data = QA_SAMPLE + [tx("p", "2026-10-30", "Payroll", "1000.00", "Income")]
    assert [(m.month, m.income, m.spending) for m in monthly_totals(data)] == [
        ("2026-10", Decimal("1000.00"), Decimal("0.00")),
        ("2026-11", Decimal("0.00"), Decimal("60.00")),
    ]


def test_csv_loader_keeps_cents_and_rejects_missing_amount(tmp_path):
    good = tmp_path / "good.csv"
    good.write_text("date,description,amount,category\n2026-11-03,Demo Fresh Market,-32.40,Groceries\n")
    [row] = load_transactions_csv(good)
    assert row.amount == Decimal("-32.40")

    bad = tmp_path / "bad.csv"
    bad.write_text("date,description,category\n2026-11-03,Demo Fresh Market,Groceries\n")
    with pytest.raises(ValueError, match="amount"):
        load_transactions_csv(bad)


def test_csv_loader_names_the_bad_line(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("date,description,amount\n2026-11-03,A,-1.00\n2026-13-40,B,-2.00\n")
    with pytest.raises(ValueError, match="line 3"):
        load_transactions_csv(bad)


def test_refund_in_a_spending_category_lowers_that_category_not_income():
    data = QA_SAMPLE + [
        tx("p", "2026-11-14", "Payroll", "1000.00", "Income"),
        tx("r", "2026-11-12", "Demo Fresh Market refund", "12.40", "Groceries"),
        tx("u", "2026-11-13", "Unreviewed deposit", "5.00"),  # no category yet: still income
    ]
    summary = summarize(data, date(2026, 11, 1), date(2026, 11, 30))
    assert summary.income == Decimal("1005.00")
    assert summary.spending == Decimal("47.60")  # 60.00 spent - 12.40 refunded
    assert summary.surplus == Decimal("957.40")
    groceries = next(c for c in summary.spending_by_category if c.category == "Groceries")
    assert (groceries.amount, groceries.count) == (Decimal("37.60"), 3)
    assert [(m.income, m.spending) for m in monthly_totals(data)] == [(Decimal("1005.00"), Decimal("47.60"))]


def test_savings_averages_count_a_partial_month_by_its_days():
    data = [
        tx("pay", "2026-09-01", "Payroll", "3100.00", "Income"),
        tx("d", "2026-10-07", "Demo Bistro", "-31.00", "Dining"),
    ]
    # Sep 1 to Oct 7 is 1 + 7/31 months, not 2.
    plan = suggest_savings(data)
    assert plan.months == 1.2
    assert plan.average_monthly_income == Decimal("2528.95")  # 3100 / (38/31)
