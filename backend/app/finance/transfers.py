"""Detect transfers between a user's own accounts, so they don't count as spending."""

from __future__ import annotations

from collections.abc import Iterable

from .models import TRANSFER_CATEGORY, Transaction, same_category

MAX_TRANSFER_GAP_DAYS = 3


def find_transfer_ids(
    transactions: Iterable[Transaction], max_gap_days: int = MAX_TRANSFER_GAP_DAYS
) -> set[str]:
    """Return the ids of transactions that are transfers between the user's accounts.

    A transaction is a transfer when either:

    * its category is ``Transfer`` (the user or the classifier labelled it), or
    * it pairs with an opposite movement of exactly the same amount in a *different*
      account of the same profile within ``max_gap_days`` days (e.g. -200.00 from
      chequing and +200.00 into savings the next day). Each inflow pairs at most once.

    An e-transfer to another person has no matching inflow, so it stays spending.
    """
    items = list(transactions)
    ids = {t.id for t in items if same_category(t.category, TRANSFER_CATEGORY)}
    # Include Transfer-labelled rows in pairing so a one-sided label (e.g. outflow marked
    # Transfer, inflow left uncategorized or Income) still excludes its opposite leg.
    outflows = sorted(
        (t for t in items if t.amount < 0),
        key=lambda t: (t.date, t.id not in ids, t.id),
    )
    inflows = sorted(
        (t for t in items if t.amount > 0),
        key=lambda t: (t.date, t.id not in ids, t.id),
    )
    matched_inflows: set[str] = set()
    for out in outflows:
        candidates = [
            inflow
            for inflow in inflows
            if inflow.id not in matched_inflows
            and inflow.account != out.account
            and inflow.amount == -out.amount
            and abs((inflow.date - out.date).days) <= max_gap_days
        ]
        if candidates:
            inflow = min(candidates, key=lambda i: (abs((i.date - out.date).days), i.id not in ids))
            ids.update((out.id, inflow.id))
            matched_inflows.add(inflow.id)
    return ids
