"""Shared by training (``ml/train.py``) and the API: text preparation, the keyword
baseline, the model pipeline, and per-word explanations of a prediction.

Keeping these in one module means the API prepares text exactly as training did.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline

# Payment-network words say how a card was used, not what was bought.
NOISE_WORDS = {
    "pos",
    "purchase",
    "visa",
    "debit",
    "interac",
    "preauthorized",
    "contactless",
    "on",
    "ca",
}
MONEY_IN, MONEY_OUT = "moneyin", "moneyout"
# The size of the amount, as one token: rent is large and a subscription small.
AMOUNT_BANDS = ((10, "amtunder10"), (25, "amtunder25"), (60, "amtunder60"), (150, "amtunder150"),
                (400, "amtunder400"), (1000, "amtunder1000"))  # fmt: skip
AMOUNT_OVER = "amtover1000"
AMOUNT_LABELS = {token: f"amount under CAD {limit:,}" for limit, token in AMOUNT_BANDS} | {
    AMOUNT_OVER: "amount over CAD 1,000"
}
MEANING = "meaning of the name"  # how explanations credit the sentence embedding
SPECIAL_TOKENS = frozenset({MONEY_IN, MONEY_OUT, AMOUNT_OVER, *AMOUNT_LABELS})


def amount_band(amount: Decimal) -> str:
    """The ``AMOUNT_BANDS`` token for ``abs(amount)``, e.g. ``amtunder60`` for -58.12."""
    size = abs(amount)
    return next((token for limit, token in AMOUNT_BANDS if size < limit), AMOUNT_OVER)


def prepare_text(description: str, amount: Decimal | float | str) -> str:
    """Lowercase, drop store numbers, reference codes, payment-network words and city
    noise, and add tokens for the direction of the money (in or out) and its size.

    >>> prepare_text("VISA DEBIT LOBLAWS #1032 TORONTO ON", "-58.12")
    'loblaws toronto moneyout amtunder60'
    """
    words = re.findall(r"[a-z&'.*/-]+|\S+", description.casefold())
    kept = []
    for word in words:
        if any(ch.isdigit() for ch in word):
            continue  # store numbers and reference codes
        word = word.strip(".*/-#'")
        if word and word not in NOISE_WORDS:
            kept.append(word)
    value = Decimal(str(amount))
    direction = MONEY_IN if value > 0 else MONEY_OUT
    return " ".join(kept + [direction, amount_band(value)])


class KeywordHints(BaseEstimator, TransformerMixin):
    """One 0/1 feature per category in ``KEYWORDS``: does the text contain one of its
    words? It gives the model general knowledge ("rent", "college", "barber") for a
    merchant it has never seen; the model learns how much to trust each hint."""

    def fit(self, texts: list[str], labels: object = None) -> KeywordHints:
        return self

    def transform(self, texts: list[str]) -> csr_matrix:
        rows = [[float(any(w in t for w in words)) for words in KEYWORDS.values()] for t in texts]
        return csr_matrix(np.array(rows).reshape(len(texts), len(KEYWORDS)))

    def get_feature_names_out(self, input_features: object = None) -> np.ndarray:
        return np.array(list(KEYWORDS), dtype=object)


class NameMeaning(BaseEstimator, TransformerMixin):
    """The sentence embedding of the merchant words (special tokens removed), from the
    same Sentence Transformers model the Tax Learning Centre uses. It carries general
    knowledge a store name alone doesn't: "nintendo" is near games, "distributel" near
    internet. The model itself is loaded on first use and never pickled.

    Raises:
        OSError: on first use, if the embedding model isn't cached and can't be downloaded.
    """

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.model_name = model_name

    def fit(self, texts: list[str], labels: object = None) -> NameMeaning:
        return self

    def transform(self, texts: list[str]) -> csr_matrix:
        names = [" ".join(w for w in t.split() if w not in SPECIAL_TOKENS) for t in texts]
        missing = sorted({n for n in names if n not in _EMBEDDINGS})
        if missing:
            from app.rag.embeddings import load_sentence_model

            vectors = load_sentence_model(self.model_name).encode(
                missing, batch_size=256, convert_to_numpy=True, normalize_embeddings=True
            )
            if len(_EMBEDDINGS) > 50_000:
                _EMBEDDINGS.clear()
            _EMBEDDINGS.update(zip(missing, vectors, strict=True))
        return csr_matrix(np.vstack([_EMBEDDINGS[n] for n in names]))

    def get_feature_names_out(self, input_features: object = None) -> np.ndarray:
        dimension = len(next(iter(_EMBEDDINGS.values()))) if _EMBEDDINGS else 384
        return np.array([f"d{i}" for i in range(dimension)], dtype=object)


_EMBEDDINGS: dict[str, np.ndarray] = {}  # name -> vector; names repeat, so encode each once


def make_features(meaning: bool = True) -> FeatureUnion:
    """Word unigrams/bigrams for whole merchant words, character 2–5-grams inside words
    so a typo or an unseen variant (``loblaw``, ``lobalws``) still matches, keyword
    hints per category (``KeywordHints``), and the name's meaning (``NameMeaning``)."""
    return FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"[^\s]+")),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2)),
            ("hint", KeywordHints()),
        ]
        + ([("meaning", NameMeaning())] if meaning else [])
    )


def make_model(kind: str, strength: float) -> BaseEstimator:
    """``strength`` is NB's alpha, or C for logistic regression and the linear SVM."""
    if kind == "naive_bayes":
        return MultinomialNB(alpha=strength)
    if kind == "logistic_regression":
        return LogisticRegression(C=strength, max_iter=2000)
    if kind == "linear_svm":
        from sklearn.svm import LinearSVC

        # Calibrated so it gives probabilities, which the review threshold needs.
        return CalibratedClassifierCV(LinearSVC(C=strength, random_state=0), cv=3, method="sigmoid")
    raise ValueError(f"unknown model kind {kind!r}")


def make_pipeline(kind: str, strength: float) -> Pipeline:
    """Features plus model. Naive Bayes needs non-negative counts, so it gets the text
    features without the embedding (``NameMeaning``)."""
    features = make_features(meaning=kind != "naive_bayes")
    return Pipeline([("features", features), ("model", make_model(kind, strength))])


# --- rule-based baseline ----------------------------------------------------------------

KEYWORDS: dict[str, tuple[str, ...]] = {
    "Transfer": ("transfer", "tfr", "payment thank you", "payment online"),
    "Income": ("payroll", "salary", "deposit", "refund", "benefit", "credit", "interest paid", "scholarship"),
    "Housing": ("rent", "property", "condo", "residence", "landlord", "tenant"),
    "Education": ("university", "college", "tuition", "bookstore", "polytechnic", "ielts"),
    "Fees": ("fee", "nsf", "overdraft", "service charge"),
    "Transport": (
        "presto",
        "ttc",
        "transit",
        "uber trip",
        "parking",
        "rail",
        "petro",
        "esso",
        "shell",
        "pioneer gas",
    ),
    "Utilities": ("hydro", "gas", "water", "internet", "utilities"),
    "Phone": ("mobile", "wireless", "mobility"),
    "Subscriptions": ("netflix", "spotify", "disney", "prime", "subscr", "membership", ".com/bill"),
    "Health": ("pharmacy", "dental", "clinic", "physio", "fitness", "drug mart"),
    "Personal": ("barber", "hair", "salon", "nail", "dry clean", "laundr", "day spa", "lash"),
    "Dining": (
        "tim hortons",
        "starbucks",
        "pizza",
        "eats",
        "coffee",
        "sushi",
        "burrito",
        "doordash",
        "bistro",
    ),
    "Groceries": ("grocer", "market", "supermarket", "frills", "loblaws", "metro", "sobeys", "foods"),
    "Entertainment": ("cineplex", "steam", "ticket", "playstation", "museum"),
    "Shopping": ("amazon", "amzn", "walmart", "canadian tire", "ikea", "best buy", "dollarama", "outlet"),
}


class KeywordBaseline(BaseEstimator, ClassifierMixin):
    """The rule a person would write first: the first category whose keyword appears in
    the description (checked in ``KEYWORDS`` order), else Income for money in and the
    most common training category for money out."""

    def fit(self, texts: list[str], labels: list[str]) -> KeywordBaseline:
        out_labels = [y for x, y in zip(texts, labels, strict=True) if MONEY_OUT in x.split()]
        values, counts = np.unique(out_labels or labels, return_counts=True)
        self.fallback_ = str(values[np.argmax(counts)])
        self.classes_ = np.unique(labels)
        return self

    def predict(self, texts: list[str]) -> np.ndarray:
        return np.array([self._predict_one(t) for t in texts])

    def _predict_one(self, text: str) -> str:
        for category, words in KEYWORDS.items():
            if any(w in text for w in words):
                return category
        return "Income" if MONEY_IN in text.split() else self.fallback_


# --- explanations -----------------------------------------------------------------------


@dataclass(frozen=True)
class WordWeight:
    word: str
    weight: float  # positive pushes toward the predicted category


def _class_weights(model: BaseEstimator, class_index: int) -> np.ndarray:
    """Per-feature weights for one class, for the three model kinds we train."""
    if isinstance(model, LogisticRegression):
        if model.coef_.shape[0] == 1:
            return model.coef_[0] if class_index == 1 else -model.coef_[0]
        return model.coef_[class_index]
    if isinstance(model, MultinomialNB):
        log_prob = model.feature_log_prob_
        return log_prob[class_index] - log_prob.mean(axis=0)
    if isinstance(model, CalibratedClassifierCV):
        return np.mean([c.estimator.coef_[class_index] for c in model.calibrated_classifiers_], axis=0)
    raise TypeError(f"can't explain a {type(model).__name__}")


def explain(pipeline: Pipeline, text: str, category: str, top: int = 4) -> list[WordWeight]:
    """The words in ``text`` that pushed the model hardest toward ``category``.

    Each feature's contribution is its value times the class weight. Character n-grams
    are credited to the words they occur in, so the result is in plain words; the
    embedding's dimensions are added up as one entry, ``MEANING``.
    """
    features: FeatureUnion = pipeline.named_steps["features"]
    model = pipeline.named_steps["model"]
    class_index = list(model.classes_).index(category)
    vector = features.transform([text]).tocsr()
    weights = _class_weights(model, class_index)
    names = features.get_feature_names_out()

    words = text.split()
    totals: dict[str, float] = {}
    for index, value in zip(vector.indices, vector.data, strict=True):
        contribution = float(value * weights[index])
        group, _, gram = names[index].partition("__")
        if group == "meaning":
            totals[MEANING] = totals.get(MEANING, 0.0) + contribution
            continue
        if group == "word":
            owners = [w for w in gram.split() if w in words]
        elif group == "hint":
            # credit a keyword hint to the words that contain one of that category's keywords
            matched = [k for k in KEYWORDS.get(gram, ()) if k in text]
            owners = [w for w in words if any(k in w or w in k.split() for k in matched)] or words[:1]
        else:
            # char_wb pads each word with spaces (" word "), so keep boundary spaces when matching.
            owners = [w for w in words if gram in f" {w} "]
        for owner in owners:
            totals[owner] = totals.get(owner, 0.0) + contribution / len(owners)
    ranked = sorted(totals.items(), key=lambda kv: -kv[1])
    return [WordWeight(w, round(v, 3)) for w, v in ranked[:top] if v > 0]
