# TaxBuddy synthetic transaction dataset

**Owner:** Emmanuel · **Version:** v1.0 (2026-12-07) · **Random seed:** 42

All data is synthetic. No real people, accounts, card numbers or SINs.

## How to rebuild it

Run these from the repo root. Requires `pandas`, `scikit-learn` and `pytest`.

```bash
python data/generate_transactions.py   # -> data/raw/transactions_raw.csv
python data/clean_transactions.py      # -> data/processed/*.csv
python data/check_data_quality.py      # quality and leakage checks (exit 1 on failure)
python ml/leakage_check.py             # baseline scores + 0.95 leakage warning
pytest tests/test_dataset.py
```

## Accepted CSV layout (for import)

| Column | Type | Example | Notes |
| --- | --- | --- | --- |
| `date` | ISO date `YYYY-MM-DD` | `2026-11-03` | Cleaning converts `DD/MM/YYYY` to ISO. |
| `description` | text | `POS PURCHASE LOBLAWS #1043 OTTAWA ON` | Raw bank text. This is the model's input feature. |
| `amount` | number, 2 decimals, CAD | `-32.40` | **Negative = money out, positive = money in.** No `$` sign. |
| `category` | one of the 12 categories below | `Groceries` | Optional on import; required for training. |

`data/samples/qa_sample_november_2026.csv` holds the three purchases from the QA checklist in this layout (groceries CAD 50.00, total CAD 60.00).

## Extra columns in the training files

| Column | Meaning | Use as a model feature? |
| --- | --- | --- |
| `transaction_id` | Unique ID such as `T00042`. | No |
| `merchant` | Clean merchant name before noise was added. | **No.** It's only for grouping and leakage checks. |
| `merchant_pool` | `seen`, `unseen` (held out) or `ambiguous`. | No |
| `label_noise` | `1` if the label is a deliberate human-style mistake. | No |

## Categories (12)

Groceries, Dining, Transport, Housing, Utilities & Phone, Shopping, Subscriptions, Health, Education, Income, Transfers, Bank Fees.

Income is always positive. Transfers can go either way. Every other category is negative (spending).

## How the dataset avoids the "near 100%" problem

The professor's feedback: if we generate the labels, the classifier learns our own rules. So the generator makes the task hard on purpose:

| Technique | What it does |
| --- | --- |
| Noisy descriptions | POS/VISA DEBIT/SQ * prefixes, store numbers, cities, mixed casing, double spaces and truncation at 14–30 characters |
| Typos | 15% of descriptions have a swapped, dropped or doubled letter (`LOBLWAS`) |
| Ambiguous merchants | 12% of rows. WALMART, COSTCO, AMAZON, UBER, SHOPPERS DRUG MART, PAYPAL, INTERAC E-TRANSFER, CIRCLE K and APPLE.COM/BILL each map to two or three categories, so the description alone can't decide the label. |
| Label noise | 3% of labels are wrong, like real user mistakes |
| Unseen-merchant test | About 30% of merchants per category (at least 2) are held out of training entirely and appear only in `test_unseen.csv` |
| Raw data problems | 2% of raw rows have a blank amount or category, a `DD/MM/YYYY` date, a `$` sign or extra spaces, and about 1% are exact duplicates. `clean_transactions.py` fixes or removes them. |

## Splits

| File | Rows | Contents |
| --- | ---: | --- |
| `train.csv` | 3,225 | Seen and ambiguous merchants (70%, stratified) |
| `val.csv` | 691 | Same pool (15%). Use it to choose models and thresholds. |
| `test_seen.csv` | 692 | Same pool (15%). Final check on known stores. |
| `test_unseen.csv` | 1,347 | Only held-out merchants. Final check on new stores. |

Cleaning report: 6,060 raw rows. 31 dates were converted, 24 `$` signs removed, 47 rows with missing values dropped and 58 duplicates removed, leaving 5,955 clean rows.

## Baseline sanity check (`ml/leakage_check.py`)

TF-IDF character 2–4 grams + Logistic Regression, trained on `train.csv`:

| Split | Macro F1 | Accuracy |
| --- | ---: | ---: |
| val | 0.913 | 0.907 |
| test_seen | 0.898 | 0.890 |
| **test_unseen** | **0.382** | **0.373** |

- No score is above 0.95, so there's no leakage warning.
- `check_data_quality.py` confirms that no `test_unseen` merchant appears in `train` and that 0% of unseen descriptions match training text.
- **Finding:** the model scores about 0.90 on stores it has seen but only 0.38 on new stores. It memorises merchant names instead of learning what kind of business a name refers to. It still generalises where the text carries the meaning (Bank Fees 0.92, Income 0.85, Transfers 0.80) and fails on brand names it has never seen (KOODO, SKYLINE LIVING, GIANT TIGER). This is why the app flags uncertain categories so the user can confirm or correct them. The final model should report its `test_unseen` score, not only `val`.

## How the app's category model uses this dataset

Since 2026-12-09 `ml/train.py` trains the app's model on its own generated data plus `train.csv` and `val.csv` from this folder. It maps the labels to the app's 15 categories: `Bank Fees` → `Fees`, `Transfers` → `Transfer`, and `Utilities & Phone` by merchant (mobile carriers, Rogers and Bell → `Phone`. Enbridge Gas, Hydro Ottawa and TekSavvy → `Utilities`). `Utilities & Phone` rows from any other merchant are label errors with no honest mapping and are dropped. `test_seen.csv` and `test_unseen.csv` are scored once as extra held-out checks, with label-error rows left out. Results and the reasons for the switch are in "Why the model trains on both datasets" in the [evaluation notes](../TaxBuddy-Documentation/EVALUATION.md#why-the-model-trains-on-both-datasets).
