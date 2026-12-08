"""Load the trained category model and predict, with a confidence and an explanation.

The model and its card are produced by ``ml/train.py`` into ``ml/artifacts/`` (committed,
so the app runs without training first). Below the card's threshold a prediction is
stored as a suggestion with ``needs_review=True``; the user confirms or corrects it.
"""

from __future__ import annotations

import json
import logging
import warnings
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import joblib

from app.imports.csv_import import Categorization

from .features import AMOUNT_LABELS, MONEY_IN, MONEY_OUT, WordWeight, explain, prepare_text

REPO_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = REPO_ROOT / "ml" / "artifacts"
TOKEN_LABELS = {MONEY_IN: "money in", MONEY_OUT: "money out", **AMOUNT_LABELS}

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Prediction:
    category: str
    confidence: float
    needs_review: bool
    threshold: float
    top_words: list[WordWeight]
    alternatives: list[tuple[str, float]]  # next most likely categories


class CategoryClassifier:
    """The trained pipeline plus its review threshold (from ``model_card.json``)."""

    def __init__(self, pipeline: Any, card: dict[str, Any]):
        self.pipeline, self.card = pipeline, card
        self.threshold = float(card["threshold"])

    @classmethod
    def load(cls, directory: Path = ARTIFACTS) -> CategoryClassifier:
        """Load the model and warm it up, which also loads the embedding model.

        Raises:
            FileNotFoundError: the model hasn't been trained (``./scripts/train``).
            OSError: the embedding model isn't cached and can't be downloaded.
        """
        card = json.loads((directory / "model_card.json").read_text())
        with warnings.catch_warnings():
            # A scikit-learn patch-version mismatch warns but loads; the card records the training version.
            warnings.simplefilter("ignore", UserWarning)
            pipeline = joblib.load(directory / "category_model.joblib")
        pipeline.predict_proba([prepare_text("warm up", "-1.00")])  # load the embedding model now
        return cls(pipeline, card)

    def predict(self, description: str, amount: Decimal | float | str) -> Prediction:
        text = prepare_text(description, amount)
        proba = self.pipeline.predict_proba([text])[0]
        ranked = sorted(zip(self.pipeline.classes_, proba, strict=True), key=lambda kv: -kv[1])
        category, confidence = str(ranked[0][0]), float(ranked[0][1])
        words = [
            WordWeight(TOKEN_LABELS.get(w.word, w.word), w.weight)
            for w in explain(self.pipeline, text, category)
        ]
        return Prediction(
            category=category,
            confidence=round(confidence, 3),
            needs_review=confidence < self.threshold,
            threshold=self.threshold,
            top_words=words,
            alternatives=[(str(c), round(float(p), 3)) for c, p in ranked[1:3]],
        )

    def categorize(self, description: str, amount: Decimal) -> Categorization:
        """The CSV importer's ``Categorizer`` interface."""
        prediction = self.predict(description, amount)
        return Categorization(prediction.category, prediction.confidence, prediction.needs_review, "model")
