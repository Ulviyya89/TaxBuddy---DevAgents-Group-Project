"""Scheduled job: write budget, subscription and GIC-maturity alerts.

The API runs it on startup and then every ``ALERTS_INTERVAL_MINUTES`` (default 60); run
it once by hand with ``PYTHONPATH=backend .venv/bin/python -m app.jobs.alerts``. Each
alert has a ``dedupe_key``, so running the job again never writes the same alert twice.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Account, Alert, Budget, Profile
from app.finance import Transaction, find_recurring_payments, summarize
from app.finance.models import same_category
from app.finance.recurring import merchant_name, normalize_merchant

log = logging.getLogger(__name__)

BUDGET_WARNING_SHARE = Decimal("0.8")  # warn at 80% of a monthly budget
SUBSCRIPTION_NOTICE_DAYS = 7
GIC_NOTICE_DAYS = 30


@dataclass(frozen=True)
class AlertDraft:
    kind: str
    severity: str
    title: str
    message: str
    dedupe_key: str
    due_date: date | None = None


def _cad(amount: Decimal) -> str:
    return f"CAD {amount:,.2f}"


def budget_alerts(transactions: list[Transaction], budgets: list[Budget], today: date) -> list[AlertDraft]:
    """A warning at 80% of a category's monthly budget and a critical alert once over it."""
    month_start = today.replace(day=1)
    month = month_start.strftime("%Y-%m")
    spent = {c.category: c.amount for c in summarize(transactions, month_start, today).spending_by_category}
    drafts = []
    for budget in budgets:
        if budget.monthly_limit <= 0:
            continue
        amount = next((v for k, v in spent.items() if same_category(k, budget.category)), Decimal("0"))
        share = amount / budget.monthly_limit
        if share >= 1:
            level, severity = "over", "critical"
            title = f"{budget.category} is over budget"
        elif share >= BUDGET_WARNING_SHARE:
            level, severity = "near", "warning"
            title = f"{budget.category} is at {share:.0%} of its budget"
        else:
            continue
        drafts.append(
            AlertDraft(
                kind="budget",
                severity=severity,
                title=title,
                message=(
                    f"You've spent {_cad(amount)} of your {_cad(budget.monthly_limit)} "
                    f"{budget.category} budget for {month_start:%B %Y}."
                ),
                dedupe_key=f"budget:{budget.category.casefold()}:{month}:{level}",
            )
        )
    return drafts


def subscription_alerts(transactions: list[Transaction], today: date) -> list[AlertDraft]:
    """A notice for each recurring payment expected in the next seven days."""
    horizon = today + timedelta(days=SUBSCRIPTION_NOTICE_DAYS)
    drafts = []
    for payment in find_recurring_payments(transactions):
        due = payment.next_expected_date
        if today <= due <= horizon:
            drafts.append(
                AlertDraft(
                    kind="subscription",
                    severity="info",
                    title=f"{merchant_name(payment.merchant)} is due soon",
                    message=(
                        f"Your {payment.cadence} {merchant_name(payment.merchant)} payment of about "
                        f"{_cad(payment.typical_amount)} is expected on {due:%B} {due.day}."
                    ),
                    dedupe_key=f"subscription:{normalize_merchant(payment.merchant)}:{due.isoformat()}",
                    due_date=due,
                )
            )
    return drafts


def gic_alerts(accounts: list[Account], today: date) -> list[AlertDraft]:
    """A notice for each GIC maturing in the next 30 days."""
    horizon = today + timedelta(days=GIC_NOTICE_DAYS)
    drafts = []
    for account in accounts:
        due = account.maturity_date
        if account.kind == "gic" and due and today <= due <= horizon:
            drafts.append(
                AlertDraft(
                    kind="gic_maturity",
                    severity="warning",
                    title=f"{account.name} matures on {due:%B} {due.day}",
                    message=(
                        f"{account.name} ({_cad(account.balance)}) matures on "
                        f"{due:%B} {due.day}, {due.year}. "
                        "Decide whether to renew it or move the money before then."
                    ),
                    dedupe_key=f"gic:{account.id}:{due.isoformat()}",
                    due_date=due,
                )
            )
    return drafts


def generate_alerts(
    session: Session, profile: Profile, transactions: list[Transaction], today: date | None = None
) -> list[Alert]:
    """Compute ``profile``'s alerts for ``today`` from its ``transactions`` and store the
    ones not stored before. Keys are prefixed with the profile id, so two users with the
    same budget never block each other's alert.

    Returns the newly stored alerts.
    """
    today = today or date.today()
    budgets = list(session.scalars(select(Budget).where(Budget.profile_id == profile.id)))
    accounts = list(session.scalars(select(Account).where(Account.profile_id == profile.id)))
    drafts = (
        budget_alerts(transactions, budgets, today)
        + subscription_alerts(transactions, today)
        + gic_alerts(accounts, today)
    )
    drafts = [replace(d, dedupe_key=f"{profile.id}:{d.dedupe_key}") for d in drafts]
    # Remove unread alerts that no longer apply (e.g., deleted account, raised budget).
    active_keys = {d.dedupe_key for d in drafts}
    stale_stmt = delete(Alert).where(Alert.profile_id == profile.id, Alert.read_at.is_(None))
    if active_keys:
        stale_stmt = stale_stmt.where(Alert.dedupe_key.not_in(active_keys))
    session.execute(stale_stmt)
    known = set(session.scalars(select(Alert.dedupe_key)))
    new: list[Alert] = []
    for draft in drafts:
        if draft.dedupe_key in known:
            continue
        alert = Alert(profile_id=profile.id, **draft.__dict__)
        try:
            with session.begin_nested():
                session.add(alert)
                session.flush()
        except IntegrityError:
            known.add(draft.dedupe_key)
            continue
        known.add(draft.dedupe_key)
        new.append(alert)
    session.commit()
    if new:
        log.info("alerts job stored %d new alert(s)", len(new))
    return new


def generate_all_alerts(session_factory) -> list[Alert]:
    """Run the alerts job for every profile (the scheduled job and ``main``)."""
    from app.db.source import DbTransactionSource

    new: list[Alert] = []
    with session_factory() as session:
        for profile in session.scalars(select(Profile).order_by(Profile.id)).all():
            transactions = DbTransactionSource(session_factory, profile.id).list_transactions()
            new += generate_alerts(session, profile, transactions)
    return new


def main() -> None:
    from app.db.database import get_sessionmaker, init_db

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    init_db()
    print(f"{len(generate_all_alerts(get_sessionmaker()))} new alert(s)")


if __name__ == "__main__":
    main()
