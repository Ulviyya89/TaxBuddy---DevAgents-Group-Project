# Domain Glossary

> The project's ubiquitous language. Load this before naming anything (types,
> functions, tables, endpoints, UI copy. One concept gets exactly one name, and code
> uses the same words the business does.

## Terms

| Term | Meaning | In code |
| --- | --- | --- |
| Profile | One (synthetic) person's settings and data, owned by one user account. Settings → Delete all data starts it fresh and keeps the account. | `Profile` (`backend/app/db/models.py`), `PROFILE_ID`, `get_profile` (`db/source.py`) |
| Account | A chequing, savings, GIC or credit holding with a balance. Transactions are imported into an account. | `Account`, `kind` (`db/models.py`). UI `AccountsPage` |
| Transaction | One dated money movement from an imported CSV row: date, description, amount (CAD), category. | Stored: `TransactionRecord` (table `transactions`, `amount_cents`). Engine: `Transaction` (`finance/models.py`), signed, negative = money out. `to_transaction` converts |
| Category | The spending/income label on a transaction (e.g. Groceries, Transport). Predicted by the model, confirmed or corrected by the user. | `CATEGORIES` (`backend/app/categories.py`). `category_source` = import / model / user. `UNCATEGORIZED` |
| Import | Uploading a bank CSV: parse → clean → skip duplicates → categorize → store, with a report of what happened. | `parse_bank_csv`, `import_rows`, `ImportReport` (`backend/app/imports/csv_import.py`). `ImportBatch`. `POST /transactions/import` |
| Review | The queue where the user confirms or corrects categories the model wasn't confident about. Until then they count as uncategorized. | `needs_review`. `GET /transactions?needs_review=true`. `PATCH /transactions/{id}`. UI "Needs review" |
| Duplicate | A row that already exists in the account, typically from re-importing the same CSV. Skipped and reported, never counted twice. | `fingerprint` (date, amount, description, occurrence, unique per account) |
| Transfer | Money moved between the user's own accounts. Not spending or income. | `find_transfer_ids` (`finance/transfers.py`). Category `Transfer` |
| Recurring payment | A transaction that repeats on a schedule (e.g. a subscription). | `RecurringPayment`, `find_recurring_payments` (`finance/recurring.py`) |
| Paycheque | One pay record: gross pay, deductions (income tax, CPP, EI, other) and net pay. | `Paycheque` (`db/models.py`), `PaychequeIn` (net must equal gross minus deductions) |
| Savings goal | A target amount the user saves toward by a date. | `Goal`. `GoalOut.monthly_needed` |
| Savings suggestion | A computed way to save: trim a discretionary category by 15%, or review a non-essential recurring payment. | `SavingsSuggestion`, `suggest_savings` (`finance/savings.py`) |
| GIC | Guaranteed Investment Certificate: a fixed-term deposit with a maturity date (alerts fire within 30 days of it). | `Account.kind == "gic"`, `maturity_date`. `gic_alerts` |
| Surplus / deficit | Income minus expenses for a month. Shown on the dashboard. | `PeriodSummary.surplus` (`finance/spending.py`) |
| Refund | Money in that is filed under a spending category. It lowers that category's spending and is not income. Money in under `Income` or not yet categorized is income. | `is_refund` (`finance/spending.py`) |
| Net worth | Account balances minus credit card amounts owed (owed is entered as a positive number). | `net_worth` (`finance/networth.py`), `GET /accounts/net-worth` |
| Ask Buddy | The chat feature for questions about the user's own records. | `frontend/src/pages/ask/`. `POST /agent/ask` |
| Tax Learning Centre | The chat feature for federal and Ontario tax questions, answered from official sources. | `frontend/src/pages/tax/`. Tool `search_tax_guidance`. `GET /tax/sources` |
| Confidence threshold | The model probability below which a predicted category is only a suggestion and goes to review. Chosen on unseen-merchant predictions (5 folds over train + validation, holding out whole merchants) so auto-filed categories are ≥95% right (currently 0.92). | `threshold` in `ml/artifacts/model_card.json`. `Prediction.needs_review` |
| Prompt version | One file in `prompts/` (e.g. `tax_answer.v2.md`). Each version is evaluated on the agent test set. | `load_prompt("router.v3")` |
| Tool | A Python function the LLM agent may call (financial query, tax retrieval). | `Tool`, `build_tools` (`backend/app/agent/tools.py`) |
| Citation | The visible link from a tax answer to the official page (CRA or Ontario government) that supports it. | `SourceRef` in `AgentResponse.sources` |
| No-match rule | When retrieval finds no supporting passage, the answer says it lacks evidence instead of answering. | `RetrievalResult.no_match`. `status="no_match"` |
| Document chunk | A passage of an official tax document, stored with its embedding and source URL. | `Chunk` (`backend/app/rag/documents.py`) |
| Budget | A monthly spending limit for one category. Alerts fire at 80% and 100%. | `Budget` (`db/models.py`), `budget_alerts` |
| Alert | A stored notice from the scheduled job (budget, subscription due, GIC maturing), shown on the dashboard until marked read. | `Alert` (`dedupe_key`, `read_at`). `generate_alerts` (`backend/app/jobs/alerts.py`) |
| Category correction | A user's change to a model-suggested category, kept as training data for the next model. | `CategoryCorrection` (`db/models.py`) |
| Synthetic data | Generated, fictitious personal and financial data. The only kind this project uses. | `ml/generate_data.py`, `data/demo/`, `evaluation/transactions.csv` |

Tax forms users ask about: **T4** (employment income slip), **T4A** (other income,
e.g. scholarships), **T2202** (tuition and enrolment certificate). Ontario benefits
include the **Ontario Trillium Benefit**.

## Naming rules

- **One concept, one name.** If the business says "customer", the code never says
  "client" or "user" for the same thing.
- **No synonyms across layers.** The API field, DB column, and UI label for a concept
  share a root name.
- **New domain concept?** Add it to this table in the same change that introduces it.
- **Canadian spelling** in UI copy: "paycheque", "chequing", "behaviour".

## Things that look similar but aren't

- *Ask Buddy* (questions about the user's own records, answered by calculation) vs
  *Tax Learning Centre* (general tax questions, answered by retrieval with citations).
  Both screens call the same agent (`POST /agent/ask`). The agent picks the tool from
  the question, and the response says which.
- *Transfer* vs *spending*: money moved between the user's own accounts is not spending
  and must not inflate category or total spending.
- *Duplicate* vs *recurring payment*: the same row imported twice is a duplicate. The
  same merchant and amount on different dates is a recurring payment.
- *Suggested* vs *confirmed* category: a model prediction is a suggestion until the
  user saves it. Uncertain predictions are flagged for review.
