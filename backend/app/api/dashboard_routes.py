"""Dashboard overview, alerts, and loading or clearing the demo profile."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agent.tools import to_jsonable
from app.auth import current_profile
from app.db.database import get_session
from app.db.demo import clear_profile, seed_demo
from app.db.models import Account, Alert, Budget, Goal, Profile, TransactionRecord
from app.db.source import owned_by
from app.finance import TransactionSource, find_recurring_payments, monthly_totals, net_worth, summarize
from app.imports.csv_import import Categorizer
from app.jobs.alerts import generate_alerts
from app.services import get_categorizer, get_transaction_source

from .profile_routes import budgets_out, goal_out
from .schemas import AlertOut, AlertPatch, ImportReportOut

router = APIRouter()

TREND_MONTHS = 6


def _month_bounds(month: str) -> tuple[date, date]:
    start = date.fromisoformat(f"{month}-01")
    next_month = date(start.year + start.month // 12, start.month % 12 + 1, 1)
    return start, date.fromordinal(next_month.toordinal() - 1)


def _previous_month(month: str) -> str:
    start = date.fromisoformat(f"{month}-01")
    return f"{start.year - 1}-12" if start.month == 1 else f"{start.year}-{start.month - 1:02d}"


@router.get("/dashboard", tags=["dashboard"])
def dashboard(
    month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-11"]),
    session: Session = Depends(get_session),
    source: TransactionSource = Depends(get_transaction_source),
    profile: Profile = Depends(current_profile),
) -> dict[str, Any]:
    """Everything the dashboard shows for one month (default: this month, or the latest
    month with transactions). Credit balances are money owed and count against the total."""
    transactions = source.list_transactions()
    months = sorted({t.date.strftime("%Y-%m") for t in transactions})
    this_month = date.today().strftime("%Y-%m")
    month = month or (this_month if this_month in months or not months else months[-1])
    start, end = _month_bounds(month)
    prev_start, prev_end = _month_bounds(_previous_month(month))

    accounts = session.scalars(
        select(Account).where(Account.profile_id == profile.id).order_by(Account.id)
    ).all()
    by_kind: dict[str, Decimal] = {}
    for account in accounts:
        by_kind[account.kind] = by_kind.get(account.kind, Decimal("0")) + account.balance
    worth = net_worth((a.kind, a.balance) for a in accounts)

    alerts = session.scalars(
        select(Alert).where(Alert.profile_id == profile.id, Alert.read_at.is_(None)).order_by(Alert.id.desc())
    ).all()
    goals = session.scalars(select(Goal).where(Goal.profile_id == profile.id).order_by(Goal.id)).all()
    budgets = session.scalars(
        select(Budget).where(Budget.profile_id == profile.id).order_by(Budget.category)
    ).all()
    review_count = session.scalar(
        select(func.count())
        .select_from(TransactionRecord)
        .where(owned_by(profile.id), TransactionRecord.needs_review.is_(True))
    )

    return to_jsonable(
        {
            "profile": {"display_name": profile.display_name, "onboarded": profile.onboarded},
            "month": month,
            "months_available": months,
            "is_current_month": month == this_month,
            "balances": {
                "net_worth": worth,
                "by_kind": by_kind,
                "accounts": [
                    {
                        "id": a.id,
                        "name": a.name,
                        "kind": a.kind,
                        "balance": a.balance,
                        "maturity_date": a.maturity_date,
                    }
                    for a in accounts
                ],
            },
            "summary": summarize(transactions, start, end),
            "previous": summarize(transactions, prev_start, prev_end),
            "trend": monthly_totals(t for t in transactions if t.date <= end)[-TREND_MONTHS:],
            "alerts": {
                "unread": len(alerts),
                "items": [AlertOut.model_validate(a).model_dump() for a in alerts[:5]],
            },
            "goals": [goal_out(g).model_dump() for g in goals],
            "budgets": [b.model_dump() for b in budgets_out(list(budgets), source)],
            "review_count": review_count or 0,
            "recurring": find_recurring_payments(transactions)[:5],
        }
    )


@router.get("/alerts", response_model=list[AlertOut], tags=["alerts"])
def list_alerts(
    unread_only: bool = False,
    session: Session = Depends(get_session),
    profile: Profile = Depends(current_profile),
):
    query = select(Alert).where(Alert.profile_id == profile.id)
    query = query.order_by(Alert.read_at.is_not(None), Alert.id.desc())
    if unread_only:
        query = query.where(Alert.read_at.is_(None))
    return session.scalars(query.limit(100)).all()


@router.patch("/alerts/{alert_id}", response_model=AlertOut, tags=["alerts"])
def mark_alert(
    alert_id: int,
    patch: AlertPatch,
    session: Session = Depends(get_session),
    profile: Profile = Depends(current_profile),
):
    alert = session.get(Alert, alert_id)
    if alert is None or alert.profile_id != profile.id:
        raise HTTPException(status_code=404, detail=f"alert {alert_id} not found")
    alert.read_at = datetime.now(UTC) if patch.read else None
    session.commit()
    return alert


@router.post("/alerts/run", response_model=list[AlertOut], tags=["alerts"])
def run_alerts(
    session: Session = Depends(get_session),
    source: TransactionSource = Depends(get_transaction_source),
    profile: Profile = Depends(current_profile),
):
    """Run the alerts job for the signed-in profile now; returns only new alerts."""
    return generate_alerts(session, profile, source.list_transactions())


@router.post("/demo/seed", response_model=ImportReportOut, tags=["demo"])
def load_demo(
    session: Session = Depends(get_session),
    categorizer: Categorizer = Depends(get_categorizer),
    source: TransactionSource = Depends(get_transaction_source),
    profile: Profile = Depends(current_profile),
):
    """Replace the signed-in user's data with the synthetic demo profile, then run the
    alerts job. Other users' data is untouched."""
    report = seed_demo(session, profile, categorizer)
    generate_alerts(session, profile, source.list_transactions())
    return ImportReportOut.from_report(report)


@router.post("/demo/reset", status_code=204, tags=["demo"])
def reset(session: Session = Depends(get_session), profile: Profile = Depends(current_profile)):
    """Delete all of the signed-in user's data and return to onboarding. The account stays."""
    clear_profile(session, profile)
