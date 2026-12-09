"""
TaxBuddy - data quality and leakage checks for the processed dataset (owner: Emmanuel).

Checks
------
- Required columns exist and have no missing values
- Every category is one of the 12 allowed categories
- Dates are valid ISO dates in 2026
- Sign convention: Income > 0, spending categories < 0
- No duplicate transactions inside a split
- No merchant from test_unseen appears in train (merchant leakage)
- How many test descriptions appear word-for-word in train (text leakage)
- Class balance per split

Exits with code 1 if any hard check fails, so it can run in CI.
Run:  python data/check_data_quality.py
"""

import sys
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent / "processed"
SPLITS = ["train", "val", "test_seen", "test_unseen"]
REQUIRED = ["transaction_id", "date", "description", "amount", "category"]
CATEGORIES = {
    "Groceries",
    "Dining",
    "Transport",
    "Housing",
    "Utilities & Phone",
    "Shopping",
    "Subscriptions",
    "Health",
    "Education",
    "Income",
    "Transfers",
    "Bank Fees",
}
POSITIVE = {"Income"}
EITHER_SIGN = {"Transfers"}


def load():
    return {s: pd.read_csv(BASE / f"{s}.csv") for s in SPLITS}


def run_checks(data):
    failures, notes = [], []

    for name, df in data.items():
        missing_cols = [c for c in REQUIRED if c not in df.columns]
        if missing_cols:
            failures.append(f"{name}: missing columns {missing_cols}")
            continue
        n_missing = int(df[REQUIRED].isna().sum().sum())
        if n_missing:
            failures.append(f"{name}: {n_missing} missing values in required columns")

        bad_cat = set(df["category"]) - CATEGORIES
        if bad_cat:
            failures.append(f"{name}: unknown categories {bad_cat}")

        dates = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
        if dates.isna().any() or (dates.dt.year != 2026).any():
            failures.append(f"{name}: invalid or out-of-range dates")

        # Sign convention (ignores rows whose label is a deliberate labelling mistake)
        clean_labels = df[df.get("label_noise", 0) == 0]
        wrong_income = clean_labels[(clean_labels["category"].isin(POSITIVE)) & (clean_labels["amount"] <= 0)]
        spend = clean_labels[~clean_labels["category"].isin(POSITIVE | EITHER_SIGN)]
        wrong_spend = spend[spend["amount"] >= 0]
        if len(wrong_income) or len(wrong_spend):
            failures.append(f"{name}: {len(wrong_income) + len(wrong_spend)} rows break the sign convention")

        dups = int(df.duplicated(subset=["date", "description", "amount"]).sum())
        if dups:
            failures.append(f"{name}: {dups} duplicate transactions")

        share = df["category"].value_counts(normalize=True)
        notes.append(
            f"{name}: {len(df)} rows | smallest class {share.idxmin()} "
            f"{share.min():.1%} | largest {share.idxmax()} {share.max():.1%}"
        )

    # Leakage between train and the unseen-merchant test
    if "merchant" in data["train"].columns:
        overlap = set(data["train"]["merchant"]) & set(data["test_unseen"]["merchant"])
        if overlap:
            failures.append(f"merchant leakage: {sorted(overlap)} appear in train AND test_unseen")
        else:
            notes.append("merchant leakage: none (test_unseen merchants never appear in train)")

    train_desc = set(data["train"]["description"].str.lower())
    for name in ["val", "test_seen", "test_unseen"]:
        same = data[name]["description"].str.lower().isin(train_desc).mean()
        notes.append(
            f"text overlap {name} vs train: {same:.1%} of descriptions appear word-for-word in train"
        )

    return failures, notes


def main():
    failures, notes = run_checks(load())
    print("Data quality notes")
    for n in notes:
        print("  -", n)
    if failures:
        print("\nFAILED checks")
        for f in failures:
            print("  x", f)
        sys.exit(1)
    print("\nAll hard checks passed.")


if __name__ == "__main__":
    main()
