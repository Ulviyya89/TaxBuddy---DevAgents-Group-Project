# ml/: agent guide

Training for the transaction category classifier. Inference code (features, the
loaded model, explanations) lives in `backend/app/ml/` so training and serving share
one `prepare_text`. The root [AGENTS.md](../AGENTS.md) applies here too.

## Map

| Path | Holds | Generated? |
| --- | --- | --- |
| `generate_data.py` | Synthetic labelled transactions (6,000 rows, 15 categories, 16 to 36 merchants each, seed 2026) with ambiguous merchants, noise and edge cases | n/a |
| `train.py` | Clean → split → add Emmanuel's rows → baseline vs NB / LogReg / Linear SVM → threshold → test once → report → MLflow | n/a |
| `compare_datasets.py` | Evidence for training on both datasets: app only vs Emmanuel's only vs combined, on four held-out sets (about 10 minutes) | n/a |
| `data/labelled_transactions.csv` | The app's training data | Yes, by `generate_data.py` |
| `../data/processed/*.csv` | Emmanuel's noisy dataset. `train.py` maps it to the app's categories (`emmanuel_category`) and adds `train` and `val` to training. `test_seen` and `test_unseen` are extra held-out checks | Yes, by `data/clean_transactions.py` (committed) |
| `artifacts/category_model.joblib`, `artifacts/model_card.json` | The served model and its metrics, threshold, confusions and explained examples (Settings shows the card) | Yes, by `train.py` |
| `reports/evaluation.md`, `reports/confusion_matrix.png` | The human-readable evaluation | Yes, by `train.py` |
| `reports/dataset_comparison.md` | Scores of the three training sets | Yes, by `compare_datasets.py` |
| `mlflow.db`, `mlruns/` | MLflow runs (gitignored) | Yes |

Retrain everything with `./scripts/train` (deterministic: same data, same model, same
report apart from its timestamp). The backend picks up the new model on restart.

## The evaluation protocol (graded, don't break it)

1. **Split before fitting anything**, TF-IDF included: 70/15/15, grouped by cleaned
   description so the same text never sits on both sides of a split. Emmanuel's train
   and validation rows join ours, minus any that reads like one of our test rows. The
   test split stays the app's own data.
2. **Choose without the test split:** the model family and its strength by validation
   macro F1, and the threshold as the lowest confidence at which auto-filed predictions
   are ≥95% right on unseen merchants (5 folds over train + validation, each holding
   out whole merchants). Validation shares merchants with training, so a threshold
   chosen there lets almost every guess about a new store through.
3. **Refit on train + validation, then touch the test split once.** Report test next to
   the training fit (over/underfitting) and the keyword baseline.
4. **Stress test** on merchants held out entirely (Emmanuel's rows from those merchants
   leave training too), and Emmanuel's `test_unseen` with its merchants removed from
   training. Report both even though they're far below the test score: they are why
   low-confidence rows go to review.
5. **Macro F1** is the headline metric because categories are imbalanced and a rare
   category (Housing, Education) matters as much as Groceries.

If you change features or the model, rerun `./scripts/train`, then update the
README's ML evaluation table and the numbers quoted in `ai/context/domain.md`
(threshold) from `ml/reports/evaluation.md`. Never quote numbers from memory.

## Rules that bite here

- **Synthetic only.** Merchants and descriptions are invented or generic chain names.
  Never paste rows from a real bank statement.
- **Training and serving share code.** Change `prepare_text`/`make_features` in
  `backend/app/ml/features.py`, never a copy in `ml/`. `tests/test_ml.py` checks the
  saved model loads and explains predictions.
- **Explanations are per word.** `explain()` credits character n-grams to the words
  they occur in. The `moneyin`/`moneyout` tokens are the amount's sign and the UI
  shows them as "money in"/"money out".
- **User corrections** are stored in `category_corrections`. Folding them into the next
  training run is a known next step, not built yet.
