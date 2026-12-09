"""
TaxBuddy - leakage sanity check for the transaction classifier (owner: Emmanuel).

A quick baseline (TF-IDF character n-grams + Logistic Regression) trained on
train.csv and scored on val, test_seen and test_unseen.

Why: the professor's rule - "treat a score above 0.95 as a leakage warning".
If this simple model scores > 0.95, the data is too easy (the model is learning
our generator's rules), and we need more noise before trusting any result.
The test_unseen score is the honest number: stores the model never saw.

Run:  python ml/leakage_check.py
"""

import json
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
REPORTS = ROOT / "ml" / "reports"
LEAKAGE_THRESHOLD = 0.95


def main():
    train = pd.read_csv(DATA / "train.csv")
    model = make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), lowercase=True, min_df=2),
        LogisticRegression(max_iter=2000, C=2.0),
    )
    model.fit(train["description"], train["category"])

    results, warnings = {}, []
    for split in ["train", "val", "test_seen", "test_unseen"]:
        df = pd.read_csv(DATA / f"{split}.csv")
        pred = model.predict(df["description"])
        macro_f1 = f1_score(df["category"], pred, average="macro")
        acc = accuracy_score(df["category"], pred)
        results[split] = {"rows": len(df), "macro_f1": round(macro_f1, 4), "accuracy": round(acc, 4)}
        if split != "train" and max(macro_f1, acc) > LEAKAGE_THRESHOLD:
            warnings.append(
                f"{split}: score above {LEAKAGE_THRESHOLD} - possible leakage, data may be too easy"
            )
        if split == "test_unseen":
            (REPORTS).mkdir(parents=True, exist_ok=True)
            (REPORTS / "unseen_classification_report.txt").write_text(
                classification_report(df["category"], pred, zero_division=0)
            )

    results["warnings"] = warnings
    (REPORTS / "leakage_check.json").write_text(json.dumps(results, indent=2))

    print(f"{'split':12s} {'rows':>6s} {'macro_f1':>9s} {'accuracy':>9s}")
    for split in ["train", "val", "test_seen", "test_unseen"]:
        r = results[split]
        print(f"{split:12s} {r['rows']:6d} {r['macro_f1']:9.3f} {r['accuracy']:9.3f}")
    print(
        "\nLEAKAGE WARNINGS:"
        if warnings
        else "\nNo leakage warning: every evaluation score is at or below 0.95."
    )
    for w in warnings:
        print("  !", w)


if __name__ == "__main__":
    main()
