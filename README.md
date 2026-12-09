# TaxBuddy

TaxBuddy helps newcomers, international students and young workers in Ontario understand their money and Canadian taxes. It imports bank transactions, sorts them with a trained model, and tracks spending, paycheques, savings and alerts. Its assistant answers spending questions with figures calculated in Python, and tax questions only from official CRA and Ontario pages, with a link to every source.

## Demo

**[Watch the three-minute demo video](https://www.youtube.com/watch?v=zIvNhBdt8zM)** · [Ask Buddy screenshot](TaxBuddy-Documentation/screenshots/ask-buddy.png)

<img src="TaxBuddy-Documentation/screenshots/dashboard.png" width="560" alt="TaxBuddy dashboard with synthetic data: transactions to review, net worth, income, spending and deficit, accounts and alerts">

## Team

| Member | Role |
| --- | --- |
| Divine | UI/UX, dashboard, navigation, components, onboarding and settings |
| Emmanuel | Synthetic transaction data, labels, data quality and ML testing |
| Ulviyya Rahimova | Manual QA, test scenarios, bug reports, user documentation and tax link checks |
| Motunrayo | Transactions, accounts, paycheques, savings, charts, Ask Buddy interface and API integration |
| Nhat (Nguyen Minh Nhat) | Tax retrieval, citations, LLM agent and tools, retrieval and tool-selection evaluation |

## Workflow diagram

```mermaid
flowchart LR
  user([User]) --> ui[React frontend]
  ui -->|/api + session cookie| api[FastAPI + Pydantic<br/>signed-in user's own data only]
  api <--> db[(PostgreSQL + pgvector)]

  subgraph import [Add transactions]
    csv[CSV: parse and clean] --> dup[Skip duplicates] --> clf[ML classifier]
    clf -->|confidence ≥ 0.92| filed[Category filed]
    clf -->|below 0.92| review{{User confirms or corrects}}
    photo[Receipt photo] --> vision[/Vision LLM: read date, store and total/] --> rcheck[Python: check values, suggest category] --> draft{{User checks and saves the draft}}
  end
  api --> csv
  api --> photo

  subgraph agent [Ask Buddy and Tax Learning Centre]
    rewrite[/LLM: rewrite a follow-up from the last 4 turns, only with chat history/] --> route
    route[/LLM: choose a tool and say why/] --> tools
    tools[Python tool, one of:<br/>spending_summary<br/>recurring_payments<br/>savings_suggestions<br/>search_tax_guidance → retriever]
    tools --> explain[/LLM: explain from tool output only/] --> guard[Python: check figures and citations]
  end
  api --> rewrite
  guard -->|answer + tool + reason + sources| ui

  job[Scheduled alerts job, hourly] --> db

  subgraph training [Training, offline]
    gen[App's synthetic data + Emmanuel's noisy dataset] --> train[TF-IDF, keyword hints, amount, name embedding<br/>model comparison, MLflow] --> model[(Model artifact)]
  end
  model --> clf
```

Slanted boxes are the only LLM steps: every figure is Python. Hexagons are where the user approves.

## How to run

**You need:** Python 3.11+, Node.js 20.19+, [Docker Desktop](https://www.docker.com/products/docker-desktop/) and [Ollama](https://ollama.com).

```bash
./scripts/setup          # .venv, npm packages, and .env copied from .env.example (fake values that work)
ollama pull qwen2.5:3b   # the local language model, once (open the Ollama app first)
./scripts/dev            # database, API on :8000, app on http://localhost:5173
```

Then choose **Create an account** and **Explore with demo data**. Run the parts separately with `docker compose up -d db`, `cd backend && ../.venv/bin/uvicorn app.main:app --port 8000` and `npm --prefix frontend run dev`. Tests: `./scripts/test`. Ran an older copy before? Reset its database once ([contributing](CONTRIBUTING.md)).

## Data

All synthetic. **Transactions:** `ml/generate_data.py` (6,000 rows, 15 categories) plus Emmanuel's noisy bank-statement dataset (5,955 rows with typos and label errors, [data dictionary](data/DATA_DICTIONARY.md)). **Cleaning:** lower-case, drop store numbers, codes and cities, add money-in/out and amount-size tokens, remove duplicates. **Tax:** 10 official pages (9 CRA, 1 Ontario) split into passages of at most 900 characters.

## Evaluation

Details and every failure case: [evaluation notes](TaxBuddy-Documentation/EVALUATION.md).

**Category model:** split 70/15/15 before fitting, chosen on validation, test split used once ([report](ml/reports/evaluation.md)).

| Model | Train macro F1 | Validation macro F1 | Test macro F1 |
| --- | --- | --- | --- |
| Keyword rules (baseline) | 0.578 | 0.571 | 0.562 |
| Naive Bayes (best setting) | 0.969 | 0.930 | n/a |
| Logistic Regression (best setting) | 0.980 | 0.947 | n/a |
| **Linear SVM, calibrated (chosen)** | 0.980 | **0.956** | **0.980** |

- **Macro F1** because categories are imbalanced and a rare one matters as much as Groceries.
- **Threshold 0.92:** the lowest confidence at which auto-filed categories were at least 95% right on unseen merchants. On test, every wrong prediction went to review.
- **Both datasets:** adding Emmanuel's data raised test macro F1 from 0.970 to 0.980 and on his unseen merchants from 0.565 to 0.649, but lowered it on the app's unseen merchants from 0.700 to 0.657 ([comparison](ml/reports/dataset_comparison.md)).
- **Fails on:** Groceries read as Shopping (Walmart sells both). About 0.65 macro F1 on new stores, so those rows go to review.

**Agent:** 20 questions with expected answers and tools (10 spending, 7 tax, 3 no-match).

| Router prompt | First run: answers, tools | After fixes: answers, tools |
| --- | --- | --- |
| v1 | 16/20, 19/20 | 17/20, 19/20 |
| v2 | 15/20, 20/20 | 17/20, 20/20 |
| **v3 (in use)** | 18/20, 20/20 | **20/20, 20/20** |

Worst failures, now fixed: "null" sent as a category gave CAD 0.00, and a rewritten T4 question retrieved the wrong box. The fixes came from this same set, so 20/20 overstates new-question accuracy.

## Explainability

- **Categories:** each prediction shows the words that drove it, with weights, confidence and runner-ups (`BURRITO BOYZ` → Dining at 97%, from "burrito" and the name's meaning).
- **AI answers:** each shows the tool picked and why, Python's figures, and the official passages with links.
- **Limits:** word weights show association, not cause. The agent's reason is a plausible account, not a trace.

## AI components

**LLM:** `qwen2.5:3b` in Ollama (OpenAI-compatible API). **Embeddings:** `all-MiniLM-L6-v2`. **Prompts** ([prompts/](prompts/README.md)): `router.v1` to `v3`, `finance_answer.v1`, `tax_answer.v1` and `v2`, `question_rewrite.v1` to `v3`, `receipt_extract.v1`.

| Tool | Purpose |
| --- | --- |
| `spending_summary` | Income, spending and surplus for a period or category |
| `recurring_payments` | Subscriptions and bills with their next date |
| `savings_suggestions` | How much could be saved each month, and where |
| `search_tax_guidance` | Official CRA and Ontario passages with links |

## Known limits and next steps

- **Risk:** the LLM states a tax rule no source supports. **Mitigation:** answers use only retrieved passages, cite them, and say "no match" below a calibrated threshold.
- **Limits:** TaxBuddy teaches and never files taxes or gives professional advice. The small local model can misread a passage it cites, and two in three new-store rows need review. [All limits](TaxBuddy-Documentation/EVALUATION.md#all-known-limits).
- **Next:** retrain on user corrections, a fresh agent test set, password reset.

## Credits

React, Vite, Tailwind CSS, FastAPI, SQLAlchemy, PostgreSQL + pgvector, scikit-learn, MLflow, Sentence Transformers, Ollama + Qwen2.5. Official CRA and Ontario pages. AI tools: [AI_USE.md](AI_USE.md). Also: [user guide](TaxBuddy-Documentation/USER_GUIDE.md), [contributing](CONTRIBUTING.md).
