"""Read one profile's stored transactions in the calculation engine's format."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.finance import Transaction

from .models import Account, TransactionRecord


def owned_by(profile_id: int):
    """A filter for transactions in the profile's accounts (transactions have no profile
    column of their own)."""
    return TransactionRecord.account_id.in_(select(Account.id).where(Account.profile_id == profile_id))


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
    """A :class:`app.finance.TransactionSource` over one profile's transactions.

    Opens a short session per call, so the agent always sees the latest imports.
    """

    def __init__(self, session_factory: Callable[[], Session], profile_id: int):
        self._session_factory = session_factory
        self.profile_id = profile_id

    def list_transactions(self) -> list[Transaction]:
        with self._session_factory() as session:
            query = (
                select(TransactionRecord)
                .where(owned_by(self.profile_id))
                .order_by(TransactionRecord.date, TransactionRecord.id)
            )
            rows = session.scalars(query)
            return [to_transaction(r) for r in rows]
