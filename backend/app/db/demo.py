"""Load and clear the synthetic demo profile (``data/demo/`` + ``evaluation/transactions.csv``).

The September–November history is the agent test set's own data, so Ask Buddy's demo
answers match the evaluation. December's rows go through the real CSV import, so they
are categorized by the classifier and some land in the review queue.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.finance import find_transfer_ids, load_transactions_csv
from app.finance.models import TRANSFER_CATEGORY
from app.imports.csv_import import Categorizer, ImportReport, fingerprint, import_rows, parse_bank_csv

from .database import REPO_ROOT
from .models import (
    Account,
    AgentLog,
    Alert,
    Budget,
    Goal,
    ImportBatch,
    Paycheque,
    Profile,
    TransactionRecord,
)

DEMO_DIR = REPO_ROOT / "data" / "demo"
HISTORY_CSV = REPO_ROOT / "evaluation" / "transactions.csv"


def clear_profile(session: Session, profile: Profile) -> None:
    """Delete the profile's accounts, transactions, paycheques, goals, budgets, alerts and
    Ask Buddy questions. Other profiles are untouched. The sign-in stays."""
    # Transactions and import batches belong to accounts; corrections cascade from transactions.
    account_ids = select(Account.id).where(Account.profile_id == profile.id)
    for model in (TransactionRecord, ImportBatch):
        session.execute(delete(model).where(model.account_id.in_(account_ids)))
    for model in (Account, Paycheque, Goal, Budget, Alert, AgentLog):
        session.execute(delete(model).where(model.profile_id == profile.id))
    profile.display_name, profile.onboarded = "", False
    session.commit()


def seed_demo(session: Session, profile: Profile, categorizer: Categorizer | None = None) -> ImportReport:
    """Replace the profile's data with the demo profile. Returns December's import report."""
    clear_profile(session, profile)
    spec = json.loads((DEMO_DIR / "profile.json").read_text())
    profile.display_name, profile.onboarded = spec["display_name"], True

    accounts: dict[str, Account] = {}
    for item in spec["accounts"]:
        account = Account(
            profile_id=profile.id,
            name=item["name"],
            kind=item["kind"],
            institution=item.get("institution", ""),
            balance=Decimal(item["balance"]),
            interest_rate=item.get("interest_rate"),
            maturity_date=date.fromisoformat(item["maturity_date"]) if item.get("maturity_date") else None,
        )
        session.add(account)
        if item.get("csv_account"):
            accounts[item["csv_account"]] = account
    session.flush()

    history = load_transactions_csv(HISTORY_CSV)
    transfers = find_transfer_ids(history)
    for t in history:
        session.add(
            TransactionRecord(
                account_id=accounts[t.account].id,
                date=t.date,
                description=t.description,
                amount=t.amount,
                category=TRANSFER_CATEGORY if t.id in transfers and not t.category else t.category,
                category_source="import",
                fingerprint=fingerprint(t.date, t.amount, t.description, 0),
            )
        )
    for item in spec["paycheques"]:
        session.add(
            Paycheque(
                profile_id=profile.id,
                employer=item["employer"],
                pay_date=date.fromisoformat(item["pay_date"]),
                **{
                    k: Decimal(item[k])
                    for k in ("gross", "income_tax", "cpp", "ei", "other_deductions", "net")
                },
            )
        )
    for item in spec["goals"]:
        session.add(
            Goal(
                profile_id=profile.id,
                name=item["name"],
                target_amount=Decimal(item["target_amount"]),
                saved_amount=Decimal(item["saved_amount"]),
                target_date=date.fromisoformat(item["target_date"]) if item.get("target_date") else None,
            )
        )
    for category, limit in spec["budgets"].items():
        session.add(Budget(profile_id=profile.id, category=category, monthly_limit=Decimal(limit)))
    session.commit()

    december = parse_bank_csv((DEMO_DIR / "december.csv").read_bytes())
    return import_rows(session, accounts["chequing"], december, "december.csv", categorizer)
