---
name: retrain-classifier
description: >-
  Retrains TaxBuddy's transaction category classifier with ./scripts/train and
  carries the new numbers (macro F1, threshold, confusions) into the README, the
  glossary and the demo. Use when asked to "retrain the model", "improve the
  classifier", "change the features/threshold", "add a category", or after editing
  ml/generate_data.py, ml/train.py or backend/app/ml/features.py.
paths: "ml/**"
---

# Retrain the Classifier

Keeps the graded ML evaluation reproducible and every quoted number traceable to
`ml/reports/evaluation.md`. The protocol (split before fitting, choose on validation,
test once) is in [ml/AGENTS.md](../../../ml/AGENTS.md). Don't restate or bend it.

## Procedure

1. **Record the current numbers:** copy `ml/reports/evaluation.md` to your scratch
   area so you can compare.
2. **Make the change** in the right place: data in `ml/generate_data.py`. Features in
   `backend/app/ml/features.py` (shared with serving). Model grid, split or threshold
   rule in `ml/train.py`. A new category also goes in `backend/app/categories.py`, the
   keyword baseline (`KEYWORDS`) and `frontend/src/pages/transactions/categoryIcons.tsx`.
3. **Retrain:** `./scripts/train`. It regenerates the data (seeded), compares the
   models on validation, picks the threshold, tests once, and rewrites
   `ml/artifacts/` and `ml/reports/`.
4. **Compare** old and new reports. If test macro F1 improved but validation didn't,
   the change was tuned to the test split: revert it. Look at the confusion matrix and
   the unseen-merchant stress test, not just the headline.
5. **Propagate the numbers**: copy them from the new report, never from memory:
   the README's ML evaluation table and threshold sentence, the threshold in
   `ai/context/domain.md` (Confidence threshold row), and the presentation notes.
6. **Restart the API** (it loads the model once) and re-import
   `data/demo/december.csv` in the browser: check which rows land in "Needs review"
   and that the explanation chips make sense.

## Definition of done

- [ ] `./scripts/test` passes (`tests/test_ml.py` loads the saved model and explains a prediction)
- [ ] `ml/reports/evaluation.md` and `ml/artifacts/model_card.json` are regenerated in the same change as the code
- [ ] Every number quoted in the README matches the new report
- [ ] Settings → "About the category model" shows the new metrics
