"""Train, compare and evaluate the transaction category classifier.

Run: ``./scripts/train`` (or ``PYTHONPATH=backend .venv/bin/python ml/train.py``).

1. **Clean** ``ml/data/labelled_transactions.csv``: trim, drop empty or unknown-label
   rows and exact duplicates; prepare text as the API does (``prepare_text``).
2. **Split** 70/15/15 *before* fitting anything, TF-IDF included, grouped by cleaned
   text: rows that read the same after cleaning (``spotify moneyout``) stay in one split,
   so the test set never contains a description the model was trained on. A separate
   **unseen-merchant stress test** holds out whole merchants to show the model's limit.
3. **Compare** the keyword baseline with Naive Bayes, logistic regression and a linear
   SVM (each with a small parameter grid) on validation macro F1. Macro F1 weighs small
   categories (Fees, Education) as much as Dining, which matters because a wrong small
   category still corrupts that budget.
4. **Threshold** on unseen merchants: 5-fold predictions over train + validation, each
   fold holding out whole merchants, so confidences look like those for a store the
   model has never seen (the case the review queue exists for). The threshold is the
   lowest confidence at which those auto-filed predictions are at least 95% right; below
   it the transaction goes to the review queue. No test row is used.
5. **Refit** the chosen setup on train + validation, then touch the **test** split once.
6. **Log** params, metrics, the confusion matrix and the model to MLflow
   (``ml/mlflow.db``; view with ``.venv/bin/mlflow ui --backend-store-uri sqlite:///ml/mlflow.db``),
   and write ``ml/artifacts/`` (model + card) and ``ml/reports/evaluation.md``.
"""

from __future__ import annotations

import csv
import json
import os
import platform
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit

ML_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ML_DIR.parent / "backend"))

from app.categories import CATEGORIES  # noqa: E402  (the app's list, so training can't drift from it)
from app.ml.features import AMOUNT_LABELS, KeywordBaseline, explain, make_pipeline, prepare_text  # noqa: E402

AMOUNT_TOKENS = frozenset(AMOUNT_LABELS)

DATA = ML_DIR / "data" / "labelled_transactions.csv"
ARTIFACTS = ML_DIR / "artifacts"
REPORTS = ML_DIR / "reports"
SEED = 7
TARGET_PRECISION = 0.95  # auto-filed categories must be right at least 19 times in 20
GRID = {
    "naive_bayes": [0.05, 0.2, 1.0],
    "logistic_regression": [2.0, 8.0, 32.0],
    "linear_svm": [0.1, 0.5, 2.0],
}


def load_clean(path: Path = DATA) -> tuple[list[dict], dict[str, int]]:
    """Read and clean the labelled rows; return them and counts of what was dropped."""
    with path.open(newline="", encoding="utf-8") as handle:
        raw = list(csv.DictReader(handle))
    dropped = Counter()
    rows, seen = [], set()
    for row in raw:
        description = " ".join((row.get("description") or "").split())
        category = (row.get("category") or "").strip()
        try:
            amount = float(row["amount"])
        except (KeyError, ValueError):
            dropped["bad amount"] += 1
            continue
        if not description:
            dropped["empty description"] += 1
            continue
        if category not in CATEGORIES:
            dropped["unknown category"] += 1
            continue
        key = (description.casefold(), round(amount, 2), category)
        if key in seen:
            dropped["exact duplicate"] += 1
            continue
        seen.add(key)
        rows.append({**row, "description": description, "amount": amount, "category": category,
                     "text": prepare_text(description, amount),
                     # split key: the description without the amount band, so the same text at
                     # two amounts can't sit on both sides of a split
                     "group": " ".join(w for w in prepare_text(description, amount).split()
                                       if w not in AMOUNT_TOKENS)})  # fmt: skip
    return rows, dict(dropped)


def grouped_split(rows: list[dict], key: str) -> tuple[list[int], list[int], list[int]]:
    """70/15/15 index split in which no value of ``rows[i][key]`` appears in two splits."""
    groups = np.array([str(r[key]).casefold() for r in rows])
    index = np.arange(len(rows))
    outer = GroupShuffleSplit(n_splits=1, test_size=0.15, random_state=SEED)
    rest, test = next(outer.split(index, groups=groups))
    inner = GroupShuffleSplit(n_splits=1, test_size=0.15 / 0.85, random_state=SEED)
    train_pos, val_pos = next(inner.split(rest, groups=groups[rest]))
    return rest[train_pos].tolist(), rest[val_pos].tolist(), test.tolist()


def scores(y_true: list[str], y_pred: list[str]) -> dict[str, float]:
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "macro_f1": f1_score(y_true, y_pred, average="macro", zero_division=0),
        "macro_precision": precision_score(y_true, y_pred, average="macro", zero_division=0),
        "macro_recall": recall_score(y_true, y_pred, average="macro", zero_division=0),
    }


def choose_threshold(confidence: np.ndarray, correct: np.ndarray) -> dict[str, float]:
    """Lowest confidence cut-off whose auto-filed predictions reach TARGET_PRECISION."""
    for threshold in np.round(np.arange(0.20, 0.96, 0.01), 2):
        accepted = confidence >= threshold
        if accepted.sum() and correct[accepted].mean() >= TARGET_PRECISION:
            return {
                "threshold": float(threshold),
                "precision_auto": float(correct[accepted].mean()),
                "coverage": float(accepted.mean()),
            }
    high = confidence >= 0.95
    return {
        "threshold": 0.95,
        "precision_auto": float(correct[high].mean()) if high.any() else 0.0,
        "coverage": float(high.mean()),
    }


def at_threshold(confidence: np.ndarray, correct: np.ndarray, threshold: float) -> dict[str, float]:
    accepted = confidence >= threshold
    return {
        "coverage": float(accepted.mean()),
        "precision_auto": float(correct[accepted].mean()) if accepted.any() else 0.0,
        "errors_caught": float((~correct & ~accepted).sum() / max((~correct).sum(), 1)),
    }


def plot_confusion(matrix: np.ndarray, labels: list[str], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 8))
    ax.imshow(matrix, cmap="Blues")
    ax.set_xticks(range(len(labels)), labels, rotation=60, ha="right", fontsize=8)
    ax.set_yticks(range(len(labels)), labels, fontsize=8)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("True")
    ax.set_title("Test-set confusion matrix")
    for i in range(len(labels)):
        for j in range(len(labels)):
            if matrix[i, j]:
                color = "white" if matrix[i, j] > matrix.max() / 2 else "#1d1d1f"
                ax.text(j, i, matrix[i, j], ha="center", va="center", fontsize=7, color=color)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main() -> None:
    import mlflow

    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI") or f"sqlite:///{ML_DIR / 'mlflow.db'}")
    experiment = "taxbuddy-category-classifier"
    if mlflow.get_experiment_by_name(experiment) is None:
        mlflow.create_experiment(experiment, artifact_location=(ML_DIR / "mlruns").as_uri())
    mlflow.set_experiment(experiment)

    rows, dropped = load_clean()
    train_idx, val_idx, test_idx = grouped_split(rows, "group")
    text = [r["text"] for r in rows]
    label = [r["category"] for r in rows]
    pick = lambda idx, seq: [seq[i] for i in idx]  # noqa: E731
    x_train, y_train = pick(train_idx, text), pick(train_idx, label)
    x_val, y_val = pick(val_idx, text), pick(val_idx, label)
    x_test, y_test = pick(test_idx, text), pick(test_idx, label)
    print(
        f"rows {len(rows)} (dropped {dropped}); "
        f"train {len(train_idx)}, val {len(val_idx)}, test {len(test_idx)}"
    )

    # 1. baseline and candidates, compared on validation only
    candidates = []
    with mlflow.start_run(run_name="model-comparison") as parent:
        split = "grouped by cleaned description (amount band left out) 70/15/15"
        mlflow.log_params({"rows": len(rows), "split": split, "seed": SEED, **{
            f"dropped_{k.replace(' ', '_')}": v for k, v in dropped.items()}})  # fmt: skip
        baseline = KeywordBaseline().fit(x_train, y_train)
        base_val = scores(y_val, baseline.predict(x_val).tolist())
        base_train = scores(y_train, baseline.predict(x_train).tolist())
        with mlflow.start_run(run_name="keyword_baseline", nested=True):
            mlflow.log_param("model", "keyword_baseline")
            mlflow.log_metrics({f"val_{k}": v for k, v in base_val.items()})
        candidates.append(
            {"model": "keyword_baseline", "strength": None, "train": base_train, "val": base_val}
        )
        for kind, strengths in GRID.items():
            for strength in strengths:
                pipe = make_pipeline(kind, strength).fit(x_train, y_train)
                train_scores = scores(y_train, pipe.predict(x_train).tolist())
                val_scores = scores(y_val, pipe.predict(x_val).tolist())
                with mlflow.start_run(run_name=f"{kind}-{strength}", nested=True):
                    mlflow.log_params({"model": kind, "strength": strength})
                    mlflow.log_metrics({f"train_{k}": v for k, v in train_scores.items()})
                    mlflow.log_metrics({f"val_{k}": v for k, v in val_scores.items()})
                candidates.append(
                    {"model": kind, "strength": strength, "train": train_scores, "val": val_scores}
                )
                print(f"{kind:20s} {strength:<5} val macro F1 {val_scores['macro_f1']:.3f}")
        best = max((c for c in candidates if c["strength"] is not None), key=lambda c: c["val"]["macro_f1"])
        print(f"chosen: {best['model']} ({best['strength']})")

        # 2. threshold on unseen-merchant predictions of the chosen setup (train + validation only)
        dev_idx = list(train_idx) + list(val_idx)
        merchants = [rows[i]["merchant"].casefold() for i in dev_idx]
        oof_conf, oof_correct = np.zeros(len(dev_idx)), np.zeros(len(dev_idx), dtype=bool)
        for fit_pos, held_pos in GroupKFold(n_splits=5).split(dev_idx, groups=merchants):
            fold = make_pipeline(best["model"], best["strength"]).fit(
                [text[dev_idx[i]] for i in fit_pos], [label[dev_idx[i]] for i in fit_pos]
            )
            held_proba = fold.predict_proba([text[dev_idx[i]] for i in held_pos])
            oof_conf[held_pos] = held_proba.max(axis=1)
            oof_correct[held_pos] = fold.classes_[held_proba.argmax(axis=1)] == np.array(
                [label[dev_idx[i]] for i in held_pos]
            )
        threshold = choose_threshold(oof_conf, oof_correct)

        # 3. refit on train + validation; the test split is used once, here
        final = make_pipeline(best["model"], best["strength"]).fit(x_train + x_val, y_train + y_val)
        proba = final.predict_proba(x_test)
        test_pred = final.classes_[proba.argmax(axis=1)]
        confidence = proba.max(axis=1)
        correct = test_pred == np.array(y_test)
        test_scores = scores(y_test, test_pred.tolist())
        fit_scores = scores(y_train + y_val, final.predict(x_train + x_val).tolist())
        base_test = scores(y_test, baseline.predict(x_test).tolist())
        flagged = at_threshold(confidence, correct, threshold["threshold"])
        labels = [c for c in CATEGORIES if c in set(y_test) | set(test_pred)]
        matrix = confusion_matrix(y_test, test_pred, labels=labels)
        confusions = Counter((t, p) for t, p in zip(y_test, test_pred, strict=True) if t != p).most_common(5)
        report = classification_report(y_test, test_pred, labels=labels, zero_division=0, output_dict=True)

        # Stress test: hold out whole merchants (their own split, never used for choices).
        m_train, _, m_test = grouped_split(rows, "merchant")
        stress = make_pipeline(best["model"], best["strength"]).fit(pick(m_train, text), pick(m_train, label))
        unseen = scores(pick(m_test, label), stress.predict(pick(m_test, text)).tolist())
        unseen_base = scores(pick(m_test, label), baseline.predict(pick(m_test, text)).tolist())

        # 4. three explained test predictions: confident and right, flagged, wrong
        examples = []
        picks = [
            (
                "confident and right",
                next((i for i in range(len(y_test)) if correct[i] and confidence[i] > 0.8), None),
            ),
            (
                "flagged for review",
                next((i for i in range(len(y_test)) if confidence[i] < threshold["threshold"]), None),
            ),
            (
                "confidently wrong",
                max(
                    (i for i in range(len(y_test)) if not correct[i]),
                    key=lambda i: confidence[i],
                    default=None,
                ),
            ),
        ]
        # A kind with no test row (e.g. nothing fell below the threshold) is left out.
        for kind_label, i in ((k, i) for k, i in picks if i is not None):
            row = rows[test_idx[i]]
            examples.append(
                {
                    "case": kind_label,
                    "description": row["description"],
                    "amount": row["amount"],
                    "true": y_test[i],
                    "predicted": str(test_pred[i]),
                    "confidence": round(float(confidence[i]), 3),
                    "top_words": [w.__dict__ for w in explain(final, x_test[i], str(test_pred[i]))],
                }
            )

        ARTIFACTS.mkdir(exist_ok=True)
        REPORTS.mkdir(exist_ok=True)
        joblib.dump(final, ARTIFACTS / "category_model.joblib", compress=3)
        plot_confusion(matrix, labels, REPORTS / "confusion_matrix.png")
        card = {
            "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "model": best["model"],
            "strength": best["strength"],
            "threshold": threshold["threshold"],
            "target_precision": TARGET_PRECISION,
            "classes": final.classes_.tolist(),
            "rows": {
                "train": len(train_idx),
                "validation": len(val_idx),
                "test": len(test_idx),
                "dropped": dropped,
            },  # fmt: skip
            "validation": {**best["val"], **{f"threshold_{k}": v for k, v in threshold.items()}},
            "train_fit": fit_scores,
            "test": {**test_scores, **{f"at_threshold_{k}": v for k, v in flagged.items()}},
            "baseline_test": base_test,
            "unseen_merchants": {"model": unseen, "baseline": unseen_base, "rows": len(m_test)},
            "top_confusions": [{"true": t, "predicted": p, "count": n} for (t, p), n in confusions],
            "per_class_f1": {c: round(report[c]["f1-score"], 3) for c in labels},
            "examples": examples,
            "versions": {"python": platform.python_version(), "scikit_learn": sklearn.__version__},
        }
        (ARTIFACTS / "model_card.json").write_text(json.dumps(card, indent=2) + "\n")
        (REPORTS / "evaluation.md").write_text(render_report(card, candidates, labels, matrix))

        mlflow.log_params({"chosen_model": best["model"], "chosen_strength": best["strength"],
                           "threshold": threshold["threshold"]})  # fmt: skip
        mlflow.log_metrics({f"test_{k}": v for k, v in test_scores.items()})
        mlflow.log_metrics({f"test_at_threshold_{k}": v for k, v in flagged.items()})
        mlflow.log_metrics({f"baseline_test_{k}": v for k, v in base_test.items()})
        mlflow.log_metrics({f"unseen_merchants_{k}": v for k, v in unseen.items()})
        mlflow.log_artifact(str(REPORTS / "confusion_matrix.png"))
        mlflow.log_artifact(str(REPORTS / "evaluation.md"))
        mlflow.log_artifact(str(ARTIFACTS / "model_card.json"))
        mlflow.log_artifact(str(ARTIFACTS / "category_model.joblib"))
        print(f"test macro F1 {test_scores['macro_f1']:.3f} (baseline {base_test['macro_f1']:.3f}); "
              f"threshold {threshold['threshold']}; MLflow run {parent.info.run_id}")  # fmt: skip


def _pct(value: float) -> str:
    return f"{value:.1%}"


def render_report(card: dict, candidates: list[dict], labels: list[str], matrix: np.ndarray) -> str:
    """The evaluation write-up, regenerated on every training run."""
    lines = [
        "# Category classifier evaluation",
        "",
        f"_Generated by `ml/train.py` on {card['trained_at']}. Do not edit by hand._",
        "",
        f"Rows: train {card['rows']['train']}, validation {card['rows']['validation']}, "
        f"test {card['rows']['test']}. Grouped by cleaned description (amount band left out), "
        "so no test description was seen in training. "
        f"Dropped while cleaning: {card['rows']['dropped'] or 'none'}.",
        "",
        "## Model comparison (validation, chosen on macro F1)",
        "",
        "| Model | Setting | Train macro F1 | Validation macro F1 | Validation accuracy |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for c in candidates:
        mark = " **(chosen)**" if c["model"] == card["model"] and c["strength"] == card["strength"] else ""
        lines.append(
            f"| {c['model']}{mark} | {c['strength'] if c['strength'] is not None else 'n/a'} | "
            f"{c['train']['macro_f1']:.3f} | {c['val']['macro_f1']:.3f} | {c['val']['accuracy']:.3f} |"
        )
    test, val = card["test"], card["validation"]
    lines += [
        "",
        "## Chosen model on the test split (used once)",
        "",
        "| Metric | Train + validation (fit) | Test | Keyword baseline, test |",
        "| --- | ---: | ---: | ---: |",
    ]
    for key in ("accuracy", "macro_f1", "macro_precision", "macro_recall"):
        lines.append(
            f"| {key} | {card['train_fit'][key]:.3f} | {test[key]:.3f} | {card['baseline_test'][key]:.3f} |"
        )
    unseen = card["unseen_merchants"]
    lines += [
        "",
        f"**Unseen-merchant stress test** ({unseen['rows']} rows whose merchants were held out entirely): "
        f"model macro F1 {unseen['model']['macro_f1']:.3f}, "
        f"keyword baseline {unseen['baseline']['macro_f1']:.3f}. "
        "Test rows share merchants with training (in other cities or spellings), so this is the "
        "figure to expect for a store the model has never seen. The keyword hints and the name's "
        "meaning carry it. "
        "That gap is why the review threshold is chosen on unseen merchants.",
        "",
        "## Review threshold",
        "",
        f"Chosen on unseen merchants: **{card['threshold']:.2f}**, the lowest confidence at which "
        f"auto-filed categories were at least {card['target_precision']:.0%} right in 5-fold predictions "
        "over train + validation that hold out whole merchants "
        f"({_pct(val['threshold_precision_auto'])} right, {_pct(val['threshold_coverage'])} auto-filed).",
        f"On test: {_pct(test['at_threshold_coverage'])} auto-filed, "
        f"{_pct(test['at_threshold_precision_auto'])} of those right. "
        f"{_pct(test['at_threshold_errors_caught'])} of all wrong predictions were sent to review.",
        "",
        "## Where it fails",
        "",
        "| True | Predicted | Count |",
        "| --- | --- | ---: |",
    ]
    lines += [f"| {c['true']} | {c['predicted']} | {c['count']} |" for c in card["top_confusions"]]
    per_class = ", ".join(f"{k} {v:.2f}" for k, v in card["per_class_f1"].items())
    lines += ["", f"Per-class F1 on test: {per_class}.", "", "![Confusion matrix](confusion_matrix.png)"]
    lines += ["", "## Explained predictions", ""]
    for ex in card["examples"]:
        words = ", ".join(f"`{w['word']}` ({w['weight']:+.2f})" for w in ex["top_words"]) or "no strong words"
        lines.append(
            f"- **{ex['case']}:** `{ex['description']}` (CAD {ex['amount']:.2f}) → {ex['predicted']} "
            f"at {ex['confidence']:.0%} (true: {ex['true']}). Words that drove it: {words}."
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
