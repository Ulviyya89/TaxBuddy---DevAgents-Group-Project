# Evaluation, explainability and known limits

The full write-up behind the README's Evaluation and Explainability sections: how each score was measured, how the category model got to its current form, why it trains on two datasets, the agent's worst failures, where the explanations can mislead, and every known limit. The README keeps the summary.

## Evaluation

### Transaction category model

Full report: [`ml/reports/evaluation.md`](../ml/reports/evaluation.md). The app's data is split 70/15/15 **before** any fitting (TF-IDF included), grouped by cleaned description so the same text never appears in two splits. Emmanuel's train and validation files join the train and validation splits (7,415 and 1,573 rows in all), leaving out any row that reads like a test row. The test split (858 rows) is the app's own data, so the test score compares directly with the model before. Models and settings were chosen on validation macro F1. The chosen model was refit on train + validation and scored on the test split once. Features: word and character TF-IDF, one keyword hint per category ("rent", "college", "barber"…) that gives the model the baseline's knowledge, a token for money in or out and the amount's size, and the meaning of the merchant name, as a Sentence Transformers embedding (`all-MiniLM-L6-v2`, the Tax Learning Centre's model, [ADR-0004](adr/0004-classifier-uses-sentence-embeddings.md)).

| Model | Train macro F1 | Validation macro F1 | Test macro F1 |
| --- | --- | --- | --- |
| Keyword rules (baseline) | 0.578 | 0.571 | 0.562 |
| Naive Bayes, text features only (best setting) | 0.969 | 0.930 | n/a |
| Logistic Regression (best setting) | 0.980 | 0.947 | n/a |
| **Linear SVM, calibrated (chosen)** | 0.980 | **0.956** | **0.980** (accuracy 0.979) |

Validation is lower than test because Emmanuel's validation rows are noisier (typos, label errors) than the app's test split.

- **Why macro F1:** categories are imbalanced, and a rare one (Housing, Education) matters as much as Groceries. Accuracy would reward ignoring them.
- **Threshold 0.92:** chosen on unseen merchants, the case the review queue exists for. Five folds over train + validation each hold out whole merchants. 0.92 is the lowest confidence at which those auto-filed predictions were at least 95% right (95.7% right, 29.0% auto-filed). On test, 89.6% were auto-filed and all of those were right. Every wrong prediction went to review. Below 0.92 the category is only a suggestion.
- **Fit:** the refit model scores 0.978 on its own training rows and 0.980 on test, so it no longer memorizes its training data the way the app-only model did (0.997 on training rows). Test rows still share merchants with training (other cities or spellings), so the test score overstates accuracy on new stores. The unseen-merchant figures below are the ones to expect.
- **How we got here (2026-12-07):** adding the Personal category first gave test macro F1 0.843 and a threshold of 0.21 that sent no wrong prediction to review. We added keyword hints and moved the threshold choice to unseen merchants (test 0.990, unseen merchants 0.758, on that data). We then doubled the data to 6,000 rows with 16 to 36 merchants per category, which made it harder (the keyword rules fell from 0.818 to 0.562 on test), and added the amount-size token and name embeddings. Each change was decided on validation and on train-only folds that hold out merchants. On those folds unseen-merchant macro F1 went 0.667 → 0.728 (amount) → 0.811 (embeddings). The final test split is new rows, scored once, but earlier test results shaped which weaknesses we worked on, so a fresh test set would still give a cleaner score.
- **Where it fails:** Groceries read as Shopping (7 test rows: Walmart and Costco sell both), Entertainment as Dining (6) and as Health (3). Entertainment is now the weakest class (F1 0.88), because Emmanuel's data has none. On a stress test of 878 rows from merchants it never saw, macro F1 is 0.657, against the keyword rules' 0.530. On Emmanuel's 1,295 rows from merchants it never saw, it is 0.649 (keyword rules 0.454). Uncertain rows go to the user.

#### Why the model trains on both datasets

Until 2026-12-09 the model trained only on the app's generated data. That data has clean, regular descriptions, so the model scored 0.970 on its own test split but only 0.565 on Emmanuel's unseen merchants, which look more like a real bank export (typos, mixed case, missing words). We trained three models with the same protocol and scored each on the same held-out sets ([`ml/reports/dataset_comparison.md`](../ml/reports/dataset_comparison.md), from `ml/compare_datasets.py`):

| Training data | App test split | App unseen merchants | Emmanuel's unseen merchants | Emmanuel's known merchants |
| --- | --- | --- | --- | --- |
| App data only (before) | 0.970 | **0.700** | 0.565 | 0.769 |
| Emmanuel's data only | 0.573 | 0.395 | 0.518 | **0.964** |
| **Both combined (in use)** | **0.980** | 0.657 | **0.649** | 0.957 |

- **Emmanuel's data alone isn't enough.** It has no Entertainment or Personal rows, so it can't predict two of the app's 15 categories.
- **Combined is the best on three of the four sets.** The biggest gain is on stores it has never seen in noisy exports (0.565 → 0.649). On the app's own test split, every wrong guess now goes to review instead of 86.4% of them.
- **The price:** on the app's own unseen merchants, macro F1 fell from 0.700 to 0.657, mostly groceries read as Transport. The model is also more careful: on Emmanuel's unseen merchants it files 31% of rows by itself (the app-only model filed 44%), so the user reviews more rows, but none of the rows it filed was wrong.
- **Why we accept that:** a wrong category the user never sees corrupts budgets and Ask Buddy's answers. A row sent to review costs one click. Real bank exports are noisy, and Emmanuel's data is the closer match to them.
- **One judgement call:** Rogers and Bell sell both mobile and home internet. The app's data files their mobile plans under Phone, so Emmanuel's `ROGERS` and `BELL CANADA` rows are mapped to Phone.

### Agent and retrieval

The agent was tested on 20 questions with expected answers and expected tools ([`evaluation/agent_questions.json`](../evaluation/agent_questions.json)): 10 about spending, 7 about tax and 3 that should get "no match". The finance answers were worked out by hand from 38 synthetic transactions. The model is `qwen2.5:3b`, and results are in [`evaluation/results/`](../evaluation/results/).

| Router prompt | Correct answers (first run) | Correct tool (first run) | Correct answers (after fixes) | Correct tool (after fixes) |
| --- | --- | --- | --- | --- |
| v1 | 16/20 | 19/20 | 17/20 | 19/20 |
| v2 | 15/20 | 20/20 | 17/20 | 20/20 |
| **v3 (in use)** | 18/20 | 20/20 | **20/20** | **20/20** |

**Two worst failures (v3, first run) and their fixes:**

1. **"How much did I earn in October 2026?" answered "CAD 0.00".** The model sent `"category": "null"` as text. The tool searched for a category called "null" and found nothing. The number check didn't catch it because 0.00 really was in the computed data. **Fix:** placeholder values such as "null" and "all" now mean all categories (`backend/app/agent/tools.py`), with a regression test.
2. **"Which line does box 14 of my T4 go on?" answered "line 34", with a CRA citation.** v3 rewrote the question as "What does box 14 of my T4 slip go on?". That wording retrieved passages that only mention box 14 in passing, so the model answered from the wrong box. **Fix:** retrieval now searches with both the rewrite and the user's own question, and ranks passages that contain the question's form and box numbers higher (`backend/app/rag/retriever.py`), with regression tests.

The fixes were found on this same question set, so 20/20 overstates accuracy on new questions. A fresh question set is needed for an unbiased score. Each version was run once at temperature 0.

**Retrieval** ([report](../evaluation/results/retrieval_sentence-transformers.md)):

- The correct official page ranks first for 6 of 7 tax questions and in the top 3 for all 7.
- The no-match threshold of **0.489** was chosen on a separate set of 8 in-scope and 8 out-of-scope questions ([`retrieval_calibration.json`](../evaluation/retrieval_calibration.json)), where it classifies 15 of 16 correctly.
- All 3 no-match test questions fall below it, so they get "no match" before the LLM is called.

## Explainability

- **Category model:** each prediction lists the words that pushed it towards its category, with their weights (character patterns are credited to the words they occur in), plus its confidence and the runner-up categories. The transaction sheet and Settings show them. Three examples from the test run:
  - `INTERAC PURCHASE BURRITO BOYZ` → Dining at 97%, driven by "burrito" and the meaning of the name. Right.
  - `CONTACTLESS Demo Beauty Bar #425` → Personal at 66%, so it went to review. Right, but "bar" also suggests Dining.
  - `Demo Textbook Store`, CAD 270.82 → Shopping at 89%, but it was a textbook (Education). The amount and the word "store" pushed it to Shopping. Its 89% is below the 0.92 threshold, so it went to review instead of being filed. Its most confident mistake on the test split was still caught.
- **Where the model's explanation can mislead:** the word weights show what the model associates with a category, not why a purchase belongs there. A new store that shares a word with a known one can inherit its category. "Meaning of the name" adds up the embedding's whole contribution and can't be broken down into words, so that part can't be checked.
- **AI answers:** every response from `POST /agent/ask` includes the tool the agent called, its one-sentence reason, the figures computed in Python (`data`), and, for tax answers, the official passages it used with their links and similarity scores. `explanation_source` says whether the model wrote the answer or a fixed sentence was used because the model's answer failed a check.
- **Where this can mislead:**
  - The reason is written by the model when it picks a tool. It is a plausible account, not a trace of how the model decided.
  - A cited passage supports the answer as a whole, not each sentence of it.
  - The similarity score shows how close a passage is to the question, not how correct the answer is.
  - The number check confirms that every amount the model states was computed in Python. It can't confirm what the model says an amount is made of. Asked "How much could I save each month?", the model correctly said CAD 85.09, but credited part of it to "moving your monthly surplus". In fact the 85.09 comes from Dining and Shopping cuts plus three subscriptions. The `data` field shows the true breakdown. A second version of `finance_answer` should make the model list the parts.

## All known limits

- TaxBuddy is educational. It does not file taxes or give professional advice, and its tax scope is federal and Ontario guidance only.
- **Risk:** the LLM could state a tax rule that no official source supports. **Mitigation:** answers are built only from retrieved passages and show their sources. A question whose best passage scores below the calibrated threshold gets a "no match" reply without calling the LLM, and the model can also decline (QA-15).
- **Small local model:** `qwen2.5:3b` sometimes misreads a passage, and the citation check can't catch that. A larger or hosted model through `.env` would reduce this.
- **Close calls on the threshold:** "Maple Moon County" scores 0.484 against a threshold of 0.489, so rephrased out-of-scope questions can pass the threshold. When that happens, the answer prompt's no-match rule is the second line of defence.
- **Factual slips despite a correct citation:** asked about the T2202, the model once said the CRA issues it. The cited page says the school does. The source link lets the user check, but the citation check can't catch a misreading.
- **Audience of a source:** the official T2202 page is written for schools, not students. The Tax Learning Centre's tuition topic asks about line 32300, whose page is written for students.
- **Savings wording:** the model sometimes credits savings to "moving your surplus". The figures under "How I got this" show the real breakdown. A `finance_answer.v2` prompt that lists the parts is the next step.
- **Unseen merchants:** on stores it has never seen, macro F1 is 0.657 on the app's data and 0.649 on Emmanuel's (keyword rules 0.530 and 0.454). About two in three of Emmanuel's new-store rows go to review. Corrections are stored in `category_corrections` but not yet used for retraining.
- **Receipt photos leave the computer.** With Muse Ember they are sent to Meta's API. Real receipts can show card digits or names, so use synthetic receipts. The prompt tells the model to leave those out, and only the date, store and total come back.
- **Accounts are simple.** Sign-in uses an email and password ([ADR-0005](adr/0005-user-accounts-with-server-side-sessions.md)). There is no email check or password reset, and the limit on failed sign-ins resets when the API restarts.
- **Easier for everyone, part 2:** text meets WCAG AA contrast, terms are explained in plain words and the review queue asks a yes/no question. Still to do: Undo for category changes, a larger-text setting, a short first-visit tour, and a usability test with people outside the team.
