"""The transaction categories users can choose and the classifier predicts.

``Transfer`` marks money moved between the user's own accounts; the calculation engine
leaves it out of income and spending.
"""

CATEGORIES = (
    "Groceries",
    "Dining",
    "Transport",
    "Housing",
    "Utilities",
    "Phone",
    "Subscriptions",
    "Shopping",
    "Entertainment",
    "Health",
    "Education",
    "Personal",
    "Fees",
    "Income",
    "Transfer",
)
