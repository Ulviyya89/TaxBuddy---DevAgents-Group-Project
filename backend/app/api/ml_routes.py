"""The category classifier: predict with an explanation, and show the model card."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints

from app.ml.classifier import REPO_ROOT, CategoryClassifier
from app.services import get_classifier

router = APIRouter(prefix="/ml", tags=["ml"])
CONFUSION_MATRIX = REPO_ROOT / "ml" / "reports" / "confusion_matrix.png"


class PredictRequest(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    amount: Decimal = Field(max_digits=12, decimal_places=2, examples=["-12.75"])


class WordOut(BaseModel):
    word: str
    weight: float


class PredictResponse(BaseModel):
    category: str
    confidence: float
    needs_review: bool
    threshold: float
    top_words: list[WordOut]
    alternatives: list[dict[str, Any]]


def _classifier(classifier: CategoryClassifier | None = Depends(get_classifier)) -> CategoryClassifier:
    if classifier is None:
        raise HTTPException(
            status_code=503, detail="the category model isn't trained yet; run ./scripts/train"
        )
    return classifier


@router.post("/predict", response_model=PredictResponse)
def predict(body: PredictRequest, classifier: CategoryClassifier = Depends(_classifier)):
    """Predict a category, its confidence, whether it needs review, and the words behind it."""
    p = classifier.predict(body.description, body.amount)
    return PredictResponse(
        category=p.category,
        confidence=p.confidence,
        needs_review=p.needs_review,
        threshold=p.threshold,
        top_words=[WordOut(word=w.word, weight=w.weight) for w in p.top_words],
        alternatives=[{"category": c, "confidence": v} for c, v in p.alternatives],
    )


@router.get("/model")
def model_card(classifier: CategoryClassifier = Depends(_classifier)) -> dict[str, Any]:
    """The model card from training: chosen model, threshold, scores, failures, examples."""
    return classifier.card


@router.get("/confusion-matrix.png", response_class=FileResponse)
def confusion_matrix_image():
    if not CONFUSION_MATRIX.exists():
        raise HTTPException(status_code=404, detail="no confusion matrix yet; run ./scripts/train")
    return FileResponse(CONFUSION_MATRIX, media_type="image/png")
