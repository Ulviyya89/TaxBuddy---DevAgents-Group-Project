"""Net worth from account balances."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from .models import CENT

CREDIT_KIND = "credit"


def net_worth(balances: Iterable[tuple[str, Decimal]]) -> Decimal:
    """What the user holds minus what they owe, in CAD.

    Args:
        balances: ``(account kind, balance)`` pairs. A ``credit`` balance is the amount
            owed and is subtracted; every other kind (chequing, savings, gic) is added.
    """
    total = sum((-b if kind == CREDIT_KIND else b for kind, b in balances), Decimal("0"))
    return total.quantize(CENT)
