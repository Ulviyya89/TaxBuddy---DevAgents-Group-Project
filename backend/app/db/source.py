"""Read the profile's stored transactions in the calculation engine's format."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.finance import Transaction

from .models import Profile, TransactionRecord

PROFILE_ID = 1  # one profile per installation; there is no login


def get_profile(session: Session) -> Profile:
    """Return the installation's profile, creating an empty one on first use."""
    profile = session.get(Profile, PROFILE_ID)
    if profile is None:
        profile = Profile(id=PROFILE_ID)
        session.add(profile)
        session.commit()
    return profile


def to_transaction(record: TransactionRecord) -> Transaction:
    """Map a stored row to the engine's ``Transaction`` (account = account name).

    A category still awaiting review is only the model's guess, so calculations treat
    the row as uncategorized until the user confirms it.
    """
    return Transaction(
        id=str(record.id),
        date=record.date,
        description=record.description,
        amount=record.amount,
        category=None if record.needs_review else record.category,
        account=record.account.name,
    )


class DbTransactionSource:
    """A :class:`app.finance.TransactionSource` over the transactions table.

    Opens a short session per call, so the agent always sees the latest imports.
    """

    def __init__(self, session_factory: Callable[[], Session]):
        self._session_factory = session_factory

    def list_transactions(self) -> list[Transaction]:
        with self._session_factory() as session:
            query = select(TransactionRecord).order_by(TransactionRecord.date, TransactionRecord.id)
            rows = session.scalars(query)
            return [to_transaction(r) for r in rows]
