"""
TaxBuddy - clean the raw synthetic transactions and split them for ML (owner: Emmanuel).

What it does
------------
1. Trims extra spaces in descriptions.
2. Converts every date to ISO format YYYY-MM-DD (fixes DD/MM/YYYY rows).
3. Removes "$" signs and converts amounts to numbers.
4. Drops rows with a missing amount or missing category (they can't be trusted).
5. Removes exact duplicate transactions (same date, description and amount),
   like the ones a double CSV import would create.
6. Splits the data:
     train.csv            - seen + ambiguous merchants, 70%
     val.csv              - seen + ambiguous merchants, 15%  (pick the model here)
     test_seen.csv        - seen + ambiguous merchants, 15%  (final check, same stores)
     test_unseen.csv      - ONLY merchants that never appear in train  (the real test)

Run:  python data/clean_transactions.py
"""

from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

SEED = 42
BASE = Path(__file__).resolve().parent
RAW = BASE / "raw" / "transactions_raw.csv"
OUT = BASE / "processed"


def clean(df):
    report = {"rows_in": len(df)}

    df["description"] = df["description"].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)

    # Dates: ISO first, then day-first for the DD/MM/YYYY rows
    iso = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    dmy = pd.to_datetime(df["date"], format="%d/%m/%Y", errors="coerce")
    report["dates_fixed"] = int((iso.isna() & dmy.notna()).sum())
    df["date"] = iso.fillna(dmy).dt.strftime("%Y-%m-%d")

    # Amounts: remove $ and commas, convert to float
    report["amounts_with_symbol"] = int(df["amount"].astype("string").str.contains(r"\$", na=False).sum())
    df["amount"] = pd.to_numeric(df["amount"].astype("string").str.replace(r"[$,]", "", regex=True),
                                 errors="coerce")

    df["category"] = df["category"].astype("string").str.strip().replace("", pd.NA)

    bad = df["amount"].isna() | df["category"].isna() | df["date"].isna() | df["description"].isna()
    report["rows_dropped_missing"] = int(bad.sum())
    df = df[~bad].copy()

    dup = df.duplicated(subset=["date", "description", "amount"], keep="first")
    report["duplicates_removed"] = int(dup.sum())
    df = df[~dup].copy()

    report["rows_out"] = len(df)
    return df, report


def split(df):
    unseen = df[df["merchant_pool"] == "unseen"]
    rest = df[df["merchant_pool"] != "unseen"]
    train, temp = train_test_split(rest, test_size=0.30, random_state=SEED, stratify=rest["category"])
    val, test_seen = train_test_split(temp, test_size=0.50, random_state=SEED, stratify=temp["category"])
    return {"train": train, "val": val, "test_seen": test_seen, "test_unseen": unseen}


def main():
    df = pd.read_csv(RAW, dtype=str, keep_default_na=False)
    df, report = clean(df)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "transactions_clean.csv", index=False)

    for name, part in split(df).items():
        part.to_csv(OUT / f"{name}.csv", index=False)
        report[f"{name}_rows"] = len(part)

    print("Cleaning report")
    for k, v in report.items():
        print(f"  {k:22s} {v}")


if __name__ == "__main__":
    main()
