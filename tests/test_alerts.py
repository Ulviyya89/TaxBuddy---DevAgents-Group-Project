"""The scheduled alerts job: budget, subscription and GIC-maturity alerts, written once."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.db.models import Account, Budget, Profile
from app.finance import Transaction
from app.jobs.alerts import budget_alerts, generate_alerts, gic_alerts, subscription_alerts

TODAY = date(2026, 12, 6)


def tx(day: date, description: str, amount: str, category: str) -> Transaction:
    return Transaction(f"{day}{description}", day, description, Decimal(amount), category)


def test_budget_warns_at_80_percent_and_flags_overspending():
    spending = [
        tx(date(2026, 12, 2), "Bistro", "-70.65", "Dining"),
        tx(date(2026, 12, 3), "Bus", "-160", "Transport"),
    ]
    budgets = [Budget(category="Dining", monthly_limit=Decimal("80")),
               Budget(category="Transport", monthly_limit=Decimal("150")),
               Budget(category="Shopping", monthly_limit=Decimal("100"))]  # fmt: skip
    alerts = {a.title: a.severity for a in budget_alerts(spending, budgets, TODAY)}
    assert alerts == {"Dining is at 88% of its budget": "warning", "Transport is over budget": "critical"}


def test_subscription_due_within_a_week():
    history = [tx(date(2026, m, 12), f"NETFLIX.COM {m}", "-16.49", "Subscriptions") for m in (9, 10, 11)]
    [alert] = subscription_alerts(history, TODAY)
    assert alert.due_date == date(2026, 12, 12) and "16.49" in alert.message
    assert alert.title == "NETFLIX.COM is due soon"
    assert subscription_alerts(history, date(2026, 11, 20)) == []


def test_gic_maturing_within_30_days():
    gic = Account(
        id=3, name="1-year GIC", kind="gic", balance=Decimal("5000"), maturity_date=date(2026, 12, 28)
    )
    [alert] = gic_alerts([gic], TODAY)
    assert alert.title == "1-year GIC matures on December 28"
    assert gic_alerts([gic], date(2026, 11, 1)) == []


def test_subscription_dedupe_ignores_changing_reference_codes():
    h1 = [tx(date(2026, m, 12), f"NETFLIX.COM {m}11", "-16.49", "Subscriptions") for m in (9, 10, 11)]
    h2 = [tx(date(2026, m, 12), f"NETFLIX.COM {m}99", "-16.49", "Subscriptions") for m in (9, 10, 11)]
    assert subscription_alerts(h1, TODAY)[0].dedupe_key == subscription_alerts(h2, TODAY)[0].dedupe_key


def test_job_is_idempotent(db_session, profile):
    db_session.add(Budget(profile_id=profile.id, category="Dining", monthly_limit=Decimal("10")))
    db_session.commit()
    spending = [tx(date(2026, 12, 2), "Bistro", "-12.00", "Dining")]
    assert len(generate_alerts(db_session, profile, spending, TODAY)) == 1
    assert generate_alerts(db_session, profile, spending, TODAY) == []


def test_generate_alerts_survives_duplicate_dedupe_key_race(db_session, profile, monkeypatch):
    from app.db.models import Alert
    from app.jobs import alerts as alerts_mod

    db_session.add(
        Alert(
            profile_id=profile.id,
            kind="budget",
            severity="critical",
            title="Existing",
            message="Existing",
            dedupe_key=f"{profile.id}:budget:dining:2026-12:over",
        )
    )
    db_session.commit()
    db_session.add(Budget(profile_id=profile.id, category="Dining", monthly_limit=Decimal("10")))
    db_session.commit()
    # Simulate a concurrent writer inserting the key after our pre-check SELECT.
    orig_scalars = db_session.scalars
    monkeypatch.setattr(
        db_session,
        "scalars",
        lambda stmt, *a, **kw: [] if "alerts.dedupe_key" in str(stmt) else orig_scalars(stmt, *a, **kw),
    )
    spending = [tx(date(2026, 12, 2), "Bistro", "-12.00", "Dining")]
    assert alerts_mod.generate_alerts(db_session, profile, spending, TODAY) == []


def test_generate_alerts_prunes_obsolete_unread_alerts_and_keeps_dismissed_deduped(db_session, profile):
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.db.models import Alert

    budget = Budget(profile_id=profile.id, category="Dining", monthly_limit=Decimal("10"))
    gic = Account(
        profile_id=profile.id,
        name="1-year GIC",
        kind="gic",
        balance=Decimal("5000"),
        maturity_date=date(2026, 12, 28),
    )
    db_session.add_all([budget, gic])
    db_session.commit()
    spending = [tx(date(2026, 12, 2), "Bistro", "-12.00", "Dining")]

    created = generate_alerts(db_session, profile, spending, TODAY)
    assert len(created) == 2

    # Dismiss the budget alert, then delete the GIC.
    budget_alert = next(a for a in created if a.kind == "budget")
    budget_alert.read_at = datetime.now(UTC)
    db_session.delete(gic)
    db_session.commit()

    assert generate_alerts(db_session, profile, spending, TODAY) == []
    remaining = list(db_session.scalars(select(Alert)))
    # Obsolete unread GIC alert was pruned; dismissed active budget alert stays deduped.
    assert [(a.kind, a.read_at is not None) for a in remaining] == [("budget", True)]


def test_two_profiles_with_the_same_budget_each_get_their_alert(db_session, profile):
    other = Profile(display_name="Sam")
    db_session.add(other)
    db_session.commit()
    for owner in (profile, other):
        db_session.add(Budget(profile_id=owner.id, category="Dining", monthly_limit=Decimal("10")))
    db_session.commit()
    spending = [tx(date(2026, 12, 2), "Bistro", "-12.00", "Dining")]

    mine = generate_alerts(db_session, profile, spending, TODAY)
    theirs = generate_alerts(db_session, other, spending, TODAY)

    assert [a.profile_id for a in mine] == [profile.id]
    assert [a.profile_id for a in theirs] == [other.id]
