"""Financial calculation engine: every number TaxBuddy shows comes from here, not the LLM."""

from .models import InMemoryTransactionSource, Transaction, TransactionSource, load_transactions_csv
from .networth import net_worth
from .recurring import RecurringPayment, find_recurring_payments
from .savings import SavingsPlan, SavingsSuggestion, suggest_savings
from .spending import MonthTotal, PeriodSummary, monthly_totals, summarize
from .transfers import find_transfer_ids

__all__ = [
    "InMemoryTransactionSource",
    "MonthTotal",
    "PeriodSummary",
    "RecurringPayment",
    "SavingsPlan",
    "SavingsSuggestion",
    "Transaction",
    "TransactionSource",
    "find_recurring_payments",
    "find_transfer_ids",
    "load_transactions_csv",
    "monthly_totals",
    "net_worth",
    "suggest_savings",
    "summarize",
]
