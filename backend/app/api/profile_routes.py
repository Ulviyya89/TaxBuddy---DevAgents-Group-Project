"""CRUD for the profile, accounts, paycheques, savings goals and budgets."""

from __future__ import annotations

import logging
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import current_profile
from app.db.database import get_session
from app.db.models import Account, Budget, Goal, Paycheque, Profile
from app.finance import TransactionSource, net_worth, summarize
from app.finance.models import CENT, same_category
from app.jobs.alerts import generate_alerts
from app.services import get_transaction_source

from .schemas import (
    CREDIT_OWED_NEGATIVE,
    AccountIn,
    AccountOut,
    AccountPatch,
    BudgetIn,
    BudgetOut,
    DeductionLine,
    GoalIn,
    GoalOut,
    GoalPatch,
    NetWorthOut,
    PaychequeIn,
    PaychequeOut,
    PaychequeSummary,
    ProfileOut,
    ProfilePatch,
)

router = APIRouter()
log = logging.getLogger(__name__)


def _get_or_404(session: Session, model, item_id: int, label: str, profile: Profile):
    """The row if it belongs to ``profile``. Another profile's row is reported as not found,
    so ids don't reveal other users' data."""
    item = session.get(model, item_id)
    if item is None or item.profile_id != profile.id:
        raise HTTPException(status_code=404, detail=f"{label} {item_id} not found")
    return item


# --- profile ----------------------------------------------------------------------------


@router.get("/profile", response_model=ProfileOut, tags=["profile"])
def read_profile(profile: Profile = Depends(current_profile)):
    """The signed-in user's profile; ``onboarded`` is false until onboarding finishes."""
    return profile


@router.patch("/profile", response_model=ProfileOut, tags=["profile"])
def update_profile(
    patch: ProfilePatch, session: Session = Depends(get_session), profile: Profile = Depends(current_profile)
):
    for key, value in patch.model_dump(exclude_none=True).items():
        setattr(profile, key, value)
    session.commit()
    return profile


# --- accounts ---------------------------------------------------------------------------


@router.get("/accounts", response_model=list[AccountOut], tags=["accounts"])
def list_accounts(session: Session = Depends(get_session), profile: Profile = Depends(current_profile)):
    return session.scalars(select(Account).where(Account.profile_id == profile.id).order_by(Account.id)).all()


@router.get("/accounts/net-worth", response_model=NetWorthOut, tags=["accounts"])
def accounts_net_worth(session: Session = Depends(get_session), profile: Profile = Depends(current_profile)):
    """Net worth across the profile's accounts: balances minus credit card amounts owed."""
    accounts = session.scalars(select(Account).where(Account.profile_id == profile.id)).all()
    return NetWorthOut(net_worth=net_worth((a.kind, a.balance) for a in accounts), accounts=len(accounts))


@router.post("/accounts", response_model=AccountOut, status_code=201, tags=["accounts"])
def create_account(
    body: AccountIn, session: Session = Depends(get_session), profile: Profile = Depends(current_profile)
):
    account = Account(profile_id=profile.id, **body.model_dump())
    session.add(account)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409, detail=f"you already have an account named {body.name!r}"
        ) from None
    return account


@router.patch("/accounts/{account_id}", response_model=AccountOut, tags=["accounts"])
def update_account(
    account_id: int,
    patch: AccountPatch,
    session: Session = Depends(get_session),
    source: TransactionSource = Depends(get_transaction_source),
    profile: Profile = Depends(current_profile),
):
    account = _get_or_404(session, Account, account_id, "account", profile)
    changes = patch.model_dump(exclude_unset=True)
    if changes.get("maturity_date") and account.kind != "gic":
        raise HTTPException(status_code=422, detail="only a GIC has a maturity date")
    if account.kind == "credit" and changes.get("balance") is not None and changes["balance"] < 0:
        raise HTTPException(status_code=422, detail=CREDIT_OWED_NEGATIVE)
    for key, value in changes.items():
        setattr(account, key, value)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="another account already has that name") from None
    generate_alerts(session, profile, source.list_transactions())
    return account


@router.delete("/accounts/{account_id}", status_code=204, tags=["accounts"])
def delete_account(
    account_id: int,
    session: Session = Depends(get_session),
    source: TransactionSource = Depends(get_transaction_source),
    profile: Profile = Depends(current_profile),
):
    """Delete an account and every transaction in it, then reconcile alerts."""
    session.delete(_get_or_404(session, Account, account_id, "account", profile))
    session.commit()
    generate_alerts(session, profile, source.list_transactions())
    return Response(status_code=204)


# --- paycheques -------------------------------------------------------------------------


@router.get("/paycheques", response_model=list[PaychequeOut], tags=["paycheques"])
def list_paycheques(session: Session = Depends(get_session), profile: Profile = Depends(current_profile)):
    query = select(Paycheque).where(Paycheque.profile_id == profile.id).order_by(Paycheque.pay_date.desc())
    return session.scalars(query).all()


@router.post("/paycheques", response_model=PaychequeOut, status_code=201, tags=["paycheques"])
def create_paycheque(
    body: PaychequeIn, session: Session = Depends(get_session), profile: Profile = Depends(current_profile)
):
    paycheque = Paycheque(profile_id=profile.id, **body.model_dump())
    session.add(paycheque)
    session.commit()
    return paycheque


@router.delete("/paycheques/{paycheque_id}", status_code=204, tags=["paycheques"])
def delete_paycheque(
    paycheque_id: int, session: Session = Depends(get_session), profile: Profile = Depends(current_profile)
):
    session.delete(_get_or_404(session, Paycheque, paycheque_id, "paycheque", profile))
    session.commit()
    return Response(status_code=204)


def _share(part: Decimal, whole: Decimal) -> float:
    return float(part / whole) if whole else 0.0


@router.get("/paycheques/summary", response_model=PaychequeSummary, tags=["paycheques"])
def paycheque_summary(
    year: int | None = Query(default=None, ge=1900, le=2100),
    session: Session = Depends(get_session),
    profile: Profile = Depends(current_profile),
):
    """Year-to-date gross, net and each deduction with its share of gross pay."""
    year = year or date.today().year
    stubs = session.scalars(
        select(Paycheque).where(
            Paycheque.profile_id == profile.id,
            Paycheque.pay_date >= date(year, 1, 1),
            Paycheque.pay_date <= date(year, 12, 31),
        )
    ).all()
    gross = sum((p.gross for p in stubs), Decimal("0"))
    net = sum((p.net for p in stubs), Decimal("0"))
    lines = [
        ("Income tax", sum((p.income_tax for p in stubs), Decimal("0"))),
        ("CPP contributions", sum((p.cpp for p in stubs), Decimal("0"))),
        ("EI premiums", sum((p.ei for p in stubs), Decimal("0"))),
        ("Other deductions", sum((p.other_deductions for p in stubs), Decimal("0"))),
    ]
    return PaychequeSummary(
        year=year,
        count=len(stubs),
        gross=gross,
        net=net,
        deductions=[DeductionLine(name=n, amount=a, share_of_gross=_share(a, gross)) for n, a in lines],
        take_home_share=_share(net, gross),
    )


# --- goals ------------------------------------------------------------------------------


def months_between(start: date, end: date) -> int:
    """Whole months from ``start`` to ``end``, counting a part month as one (0 if past)."""
    if end <= start:
        return 0
    months = (end.year - start.year) * 12 + end.month - start.month
    return max(months + (1 if end.day > start.day else 0), 1)


def goal_out(goal: Goal, today: date | None = None) -> GoalOut:
    """A goal with its progress and the monthly saving needed to reach it on time."""
    today = today or date.today()
    remaining = max(goal.target_amount - goal.saved_amount, Decimal("0"))
    months_left = months_between(today, goal.target_date) if goal.target_date else None
    monthly_needed = None
    if months_left:
        monthly_needed = (remaining / months_left).quantize(CENT, rounding=ROUND_HALF_UP)
    return GoalOut(
        id=goal.id,
        name=goal.name,
        target_amount=goal.target_amount,
        saved_amount=goal.saved_amount,
        target_date=goal.target_date,
        progress=min(_share(goal.saved_amount, goal.target_amount), 1.0),
        remaining=remaining,
        months_left=months_left,
        monthly_needed=monthly_needed,
    )


@router.get("/goals", response_model=list[GoalOut], tags=["goals"])
def list_goals(session: Session = Depends(get_session), profile: Profile = Depends(current_profile)):
    goals = session.scalars(select(Goal).where(Goal.profile_id == profile.id).order_by(Goal.id))
    return [goal_out(g) for g in goals]


@router.post("/goals", response_model=GoalOut, status_code=201, tags=["goals"])
def create_goal(
    body: GoalIn, session: Session = Depends(get_session), profile: Profile = Depends(current_profile)
):
    goal = Goal(profile_id=profile.id, **body.model_dump())
    session.add(goal)
    session.commit()
    return goal_out(goal)


@router.patch("/goals/{goal_id}", response_model=GoalOut, tags=["goals"])
def update_goal(
    goal_id: int,
    patch: GoalPatch,
    session: Session = Depends(get_session),
    profile: Profile = Depends(current_profile),
):
    goal = _get_or_404(session, Goal, goal_id, "goal", profile)
    for key, value in patch.model_dump(exclude_unset=True).items():
        setattr(goal, key, value)
    session.commit()
    return goal_out(goal)


@router.delete("/goals/{goal_id}", status_code=204, tags=["goals"])
def delete_goal(
    goal_id: int, session: Session = Depends(get_session), profile: Profile = Depends(current_profile)
):
    session.delete(_get_or_404(session, Goal, goal_id, "goal", profile))
    session.commit()
    return Response(status_code=204)


# --- budgets ----------------------------------------------------------------------------


def budgets_out(
    budgets: list[Budget], source: TransactionSource, today: date | None = None
) -> list[BudgetOut]:
    """Each budget with this month's spending in its category."""
    today = today or date.today()
    summary = summarize(source.list_transactions(), today.replace(day=1), today)
    result = []
    for budget in budgets:
        spent = next(
            (c.amount for c in summary.spending_by_category if same_category(c.category, budget.category)),
            Decimal("0.00"),
        )
        result.append(
            BudgetOut(
                category=budget.category,
                monthly_limit=budget.monthly_limit,
                spent_this_month=spent,
                share_used=_share(spent, budget.monthly_limit),
            )
        )
    return result


@router.get("/budgets", response_model=list[BudgetOut], tags=["budgets"])
def list_budgets(
    session: Session = Depends(get_session),
    source: TransactionSource = Depends(get_transaction_source),
    profile: Profile = Depends(current_profile),
):
    budgets = session.scalars(select(Budget).where(Budget.profile_id == profile.id).order_by(Budget.category))
    return budgets_out(list(budgets), source)


@router.put("/budgets", response_model=list[BudgetOut], tags=["budgets"])
def replace_budgets(
    body: list[BudgetIn],
    session: Session = Depends(get_session),
    source: TransactionSource = Depends(get_transaction_source),
    profile: Profile = Depends(current_profile),
):
    """Replace all monthly budgets; send an empty list to remove them."""
    names = [b.category.casefold() for b in body]
    if len(names) != len(set(names)):
        raise HTTPException(status_code=422, detail="each category can have only one budget")
    for old in session.scalars(select(Budget).where(Budget.profile_id == profile.id)):
        session.delete(old)
    session.flush()
    budgets = [Budget(profile_id=profile.id, **b.model_dump()) for b in body]
    session.add_all(budgets)
    session.commit()
    generate_alerts(session, profile, source.list_transactions())
    return budgets_out(sorted(budgets, key=lambda b: b.category), source)
