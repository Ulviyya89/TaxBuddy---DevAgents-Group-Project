"""Pytest checks for the synthetic transaction dataset (owner: Emmanuel).
Run from the repo root:  pytest tests/test_dataset.py
"""

import random
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data"))

import check_data_quality as dq  # noqa: E402
import clean_transactions as ct  # noqa: E402
import generate_transactions as gen  # noqa: E402

PROCESSED = ROOT / "data" / "processed"


@pytest.fixture(scope="module")
def splits():
    return dq.load()


def test_typo_changes_text_but_keeps_length_close():
    rng = random.Random(1)
    out = gen.add_typo("LOBLAWS", rng)
    assert out != "LOBLAWS" and abs(len(out) - 7) <= 1


def test_holdout_merchants_never_overlap_training_pool():
    seen, unseen = gen.split_merchants(random.Random(gen.SEED))
    for cat in gen.CATEGORIES:
        assert not set(seen[cat]) & set(unseen[cat])
        assert len(unseen[cat]) >= 2


def test_cleaning_fixes_dates_symbols_and_duplicates():
    raw = pd.DataFrame(
        {
            "date": ["03/11/2026", "2026-11-10", "2026-11-10", "2026-11-11"],
            "description": [
                "  Demo Fresh Market ",
                "Demo Corner Grocery",
                "Demo Corner Grocery",
                "Demo Bus Fare",
            ],
            "amount": ["$-32.40", "-17.60", "-17.60", ""],
            "category": ["Groceries", "Groceries", "Groceries", "Transport"],
        }
    )
    clean, report = ct.clean(raw)
    assert list(clean["date"]) == ["2026-11-03", "2026-11-10"]
    assert clean["amount"].sum() == pytest.approx(-50.00)
    assert report["duplicates_removed"] == 1 and report["rows_dropped_missing"] == 1


def test_all_hard_quality_checks_pass(splits):
    failures, _ = dq.run_checks(splits)
    assert failures == []


def test_no_merchant_leakage_into_unseen_test(splits):
    assert not set(splits["train"]["merchant"]) & set(splits["test_unseen"]["merchant"])


def test_ambiguous_merchants_have_more_than_one_label(splits):
    amb = pd.concat(splits.values())
    amb = amb[amb["merchant_pool"] == "ambiguous"]
    labels_per_merchant = amb.groupby("merchant")["category"].nunique()
    assert (labels_per_merchant > 1).all()


def test_qa_sample_matches_checklist_totals():
    sample = pd.read_csv(ROOT / "data" / "samples" / "qa_sample_november_2026.csv")
    spend = -sample["amount"]
    assert spend[sample["category"] == "Groceries"].sum() == pytest.approx(50.00)
    assert spend.sum() == pytest.approx(60.00)
