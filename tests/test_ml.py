"""Category classifier: text preparation, baseline, threshold choice, the shipped model."""

from __future__ import annotations

import pickle
import sys
from decimal import Decimal
from pathlib import Path

import numpy as np

from app.ml.classifier import CategoryClassifier
from app.ml.features import KeywordBaseline, NameMeaning, amount_band, prepare_text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ml"))
from train import choose_threshold, emmanuel_category, grouped_split, without_merchants  # noqa: E402


def test_prepare_text_drops_codes_and_network_words_and_adds_direction_and_size():
    assert (
        prepare_text("VISA DEBIT LOBLAWS #1032 TORONTO ON", "-58.12") == "loblaws toronto moneyout amtunder60"
    )
    assert prepare_text("Payroll Demo Employer", "1400") == "payroll demo employer moneyin amtover1000"


def test_amount_bands_have_exclusive_upper_limits():
    assert [amount_band(Decimal(a)) for a in ("-9.99", "10.00", "-999.99", "1000")] == [
        "amtunder10",
        "amtunder25",
        "amtunder1000",
        "amtover1000",
    ]


def test_keyword_baseline_reads_the_direction_token_wherever_it_is():
    # regression: the baseline once checked that the text *ended* with "moneyin"
    baseline = KeywordBaseline().fit(["a moneyout amtunder25", "b moneyin amtunder25"], ["Dining", "Income"])
    assert baseline.predict(["unknown moneyin amtover1000"]).tolist() == ["Income"]


def test_name_meaning_pickles_without_the_embedding_model():
    restored = pickle.loads(pickle.dumps(NameMeaning()))
    assert vars(restored) == {"model_name": "sentence-transformers/all-MiniLM-L6-v2"}


def test_categorizing_falls_back_to_review_when_the_embedding_model_cannot_load(monkeypatch):
    from app import services

    def offline(*args, **kwargs):
        raise OSError("model not cached and no network")

    monkeypatch.setattr(CategoryClassifier, "load", classmethod(offline))
    services.get_classifier.cache_clear()
    try:
        assert services.get_classifier() is None
        assert services.get_categorizer().categorize("LOBLAWS", Decimal("-5.00")).needs_review
    finally:
        services.get_classifier.cache_clear()


def test_keyword_baseline_uses_rules_then_direction():
    baseline = KeywordBaseline().fit(
        ["a moneyout", "b moneyout", "c moneyin"], ["Dining", "Dining", "Income"]
    )
    assert baseline.predict(["netflix.com moneyout", "unknown moneyin", "unknown moneyout"]).tolist() == [
        "Subscriptions",
        "Income",
        "Dining",
    ]


def test_threshold_is_lowest_cutoff_meeting_target_precision():
    confidence = np.array([0.9, 0.8, 0.7, 0.4, 0.3])
    correct = np.array([True, True, True, False, False])
    chosen = choose_threshold(confidence, correct)
    assert chosen["threshold"] == 0.41 and chosen["precision_auto"] == 1.0 and chosen["coverage"] == 0.6


def test_split_keeps_each_group_in_one_split():
    rows = [{"text": f"merchant {i % 40}"} for i in range(400)]
    train, val, test = grouped_split(rows, "text")
    groups = [{rows[i]["text"] for i in part} for part in (train, val, test)]
    assert not (groups[0] & groups[1] or groups[0] & groups[2] or groups[1] & groups[2])
    assert len(train) + len(val) + len(test) == 400


def test_shipped_model_predicts_explains_and_flags():
    model = CategoryClassifier.load()
    known = model.predict("LOBLAWS #1032 TORONTO ON", "-58.12")
    assert (known.category, known.needs_review) == ("Groceries", False)
    assert known.top_words[0].word == "loblaws"
    unfamiliar = model.predict("PAYPAL *ETSY HANDMADE", "-36.40")
    assert unfamiliar.needs_review and unfamiliar.confidence < model.threshold


def test_predict_endpoint_and_model_card(api):
    body = api.post("/ml/predict", json={"description": "TIM HORTONS #4410", "amount": "-6.45"}).json()
    assert body["category"] == "Dining" and body["top_words"]
    card = api.get("/ml/model").json()
    assert {"threshold", "test", "baseline_test", "examples"} <= card.keys()
    assert api.post("/ml/predict", json={"description": "", "amount": "1"}).status_code == 422


def test_threshold_fallback_returns_finite_zero_when_nothing_meets_target():
    import math

    chosen = choose_threshold(np.array([0.4, 0.5]), np.array([False, False]))
    assert chosen["threshold"] == 0.95
    assert chosen["precision_auto"] == 0.0 and math.isfinite(chosen["precision_auto"])
    assert chosen["coverage"] == 0.0


def test_keyword_baseline_rule_ordering_and_post_cleaning_matches():
    baseline = KeywordBaseline().fit(["a moneyout"], ["Dining"])
    cases = [
        prepare_text("CONDO FEES", "-1300.00"),
        prepare_text("UNIVERSITY OF TORONTO FEES", "-250.00"),
        prepare_text("VISA PAYMENT ONLINE", "-300.00"),
        prepare_text("PIONEER GAS #41", "-45.00"),
    ]
    assert baseline.predict(cases).tolist() == ["Housing", "Education", "Transfer", "Transport"]


def test_explain_respects_char_wb_word_boundaries():
    from app.ml.features import explain, make_pipeline

    pipe = make_pipeline("logistic_regression", 8.0).fit(
        ["condo", "condo", "coffee", "coffee", "metro", "metro"],
        ["Housing", "Housing", "Dining", "Dining", "Groceries", "Groceries"],
    )
    # "zoz" never appeared in training, and only contains interior "o" (not boundary "o "
    # or " c"). With boundary-aware char_wb matching, "zoz" gets no Housing credit.
    words = {w.word for w in explain(pipe, "condo zoz", "Housing", top=10)}
    assert "condo" in words and "zoz" not in words


def test_emmanuel_categories_map_to_the_apps_list():
    def category(label: str, merchant: str = "ANY") -> str | None:
        return emmanuel_category({"category": label, "merchant": merchant})

    assert category("Bank Fees") == "Fees" and category("Transfers") == "Transfer"
    assert category("Groceries") == "Groceries"
    assert category("Utilities & Phone", "KOODO") == "Phone"
    assert category("Utilities & Phone", "ENBRIDGE GAS") == "Utilities"
    assert category("Utilities & Phone", "TEKSAVVY") == "Utilities"
    # one of his deliberate label errors: no honest category, so the row is dropped
    assert category("Utilities & Phone", "POPEYES") is None


def test_held_out_merchants_leave_training_under_either_spelling():
    rows = [{"merchant": m} for m in ("FIDO", "FIDO MOBILE", "LOBLAWS")]
    assert without_merchants(rows, {"FIDO MOBILE"}) == [{"merchant": "LOBLAWS"}]
