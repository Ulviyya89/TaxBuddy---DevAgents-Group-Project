# TaxBuddy

TaxBuddy is a personal finance and tax education web app built by DevAgents. It helps newcomers, international students and young workers in Ontario track spending, understand their paycheques and learn how federal and Ontario tax works. A trained model sorts imported transactions, and an AI assistant answers spending questions from Python calculations and tax questions only from cited CRA and Ontario government pages.

## Project overview

Our intended users include newcomers, international students and young workers in Ontario. For example, a student could import a synthetic bank statement, check how much they spent on groceries, then ask what a T2202 is and open the government source behind the answer. The capstone uses synthetic personal and financial data. Its tax features are educational.

| Feature | What the user can do |
| --- | --- |
| Dashboard | See income, expenses and the monthly surplus or deficit in one place. |
| Transaction review | Import a bank CSV, see which rows were skipped as duplicates, and confirm or correct the categories the model wasn't sure about. Or scan a receipt photo: a vision model reads the date, store and total, and the user checks them before saving. |
| Accounts, paycheques and savings | Track balances, paycheque deductions, savings goals and guaranteed investment certificates (GICs). |
| Ask Buddy | Ask a spending question in plain language and receive an explanation based on recorded transactions and Python calculations. |
| Tax Learning Centre | Ask a federal or Ontario tax question and follow a visible citation to the relevant CRA or Ontario government source. |
| Alerts | Get warned when a budget reaches 80% or 100%, a subscription is due within 7 days, or a GIC matures within 30 days. |

## Demo

![TaxBuddy dashboard with synthetic data: net worth, alerts, income and spending chart, budgets and goals](TaxBuddy-Documentation/screenshots/dashboard.png)

Every AI answer shows how it was made ([Ask Buddy screenshot](TaxBuddy-Documentation/screenshots/ask-buddy.png)). The three-minute demo video link will be added once it is recorded.

## Documentation

| Start here | When to use it |
| --- | --- |
| [Project proposal](DevAgents_proposal.pdf) | Read the original scope, technical plan and evaluation targets. |
| [User guide](TaxBuddy-Documentation/USER_GUIDE.md) | Walk through a sample transaction import, spending question and tax question. |
| [Manual QA checklist](TaxBuddy-Documentation/qa/TEST_CHECKLIST.md) | Test a specific build and record actual results and evidence. |
| [Bug report template](TaxBuddy-Documentation/qa/BUG_REPORT_TEMPLATE.md) | Report a reproducible problem and record the outcome of a retest. |
| [Evaluation notes](TaxBuddy-Documentation/EVALUATION.md) | See how the model and the agent were measured, their failures and the limits of the explanations. |
| [AI use](AI_USE.md) | See which AI tools the team used, for what, and a case where the AI was wrong. |
| [Course requirements](ai/context/requirements.md) | Check what the capstone must deliver and how it is graded. |

## Team responsibilities

This table follows the team's updated division of work.

| Member | Primary contribution |
| --- | --- |
| Divine | UI/UX, dashboard, navigation, reusable components, onboarding and settings |
| Emmanuel | Synthetic transaction data, category labels, data quality checks and ML testing support |
| Ulviyya Rahimova | Manual QA, test scenarios, bug reports with screenshots, user documentation and tax source-link checks |
| Motunrayo | Transaction review, accounts, paycheques, savings/GICs, visualizations, Ask Buddy interface and frontend/API integration |
| Nhat (Nguyen Minh Nhat) | Tax document retrieval, citations, LLM and agent tools, retrieval accuracy and tool-selection evaluation |

## Workflow diagram

```mermaid
flowchart LR
  user([User]) --> ui[React frontend]
  ui -->|/api| api[FastAPI + Pydantic]
  api <--> db[(PostgreSQL + pgvector)]

  subgraph import [CSV import]
    csv[Parse and clean] --> dup[Skip duplicates] --> clf[ML classifier]
    clf -->|confidence ≥ 0.92| filed[Category filed]
    clf -->|below 0.92| review{{User confirms or corrects}}
  end
  api --> csv

  subgraph agent [Ask Buddy and Tax Learning Centre]
    route[/LLM: choose a tool and say why/] --> tools
    subgraph tools [Python tools]
      t1[spending_summary]
      t2[recurring_payments]
      t3[savings_suggestions]
      t4[search_tax_guidance → retriever]
    end
    tools --> explain[/LLM: explain from tool output only/] --> guard[Python: check figures and citations]
  end
  api --> route
  guard -->|answer + tool + reason + sources| ui

  job[Scheduled alerts job] --> db

  subgraph training [Training, offline]
    gen[Synthetic labelled data] --> train[TF-IDF + model comparison, MLflow] --> model[(Model artifact)]
  end
  model --> clf
```

The slanted boxes are the only LLM steps. Every other step, including every figure the user sees, is Python. The hexagon is where the user approves an action: a category the model wasn't sure about only counts once the user confirms or corrects it.

## Local setup

**Prerequisites:** Python 3.11 or later, Node.js 20.19 or later, [Docker Desktop](https://www.docker.com/products/docker-desktop/) (for PostgreSQL) and [Ollama](https://ollama.com) (for the local LLM). Allow about 4 GB of disk for the model, the database image and the packages.

A Mac's built-in `python3` is often 3.9, which is too old. Setup uses the newest `python3.11` to `python3.13` it finds, and stops with a message if there is none.

1. Install the Python dependencies (`requirements.txt`, which points to `backend/requirements.txt`) into `.venv` and the frontend's (`frontend/package.json`), and create `.env` from `.env.example`. Its values are fake and work as they are for a local run:

   ```bash
   ./scripts/setup
   ```

   To create `.env` by hand instead: `cp .env.example .env`.

2. Download the language model (1.9 GB, once). Ollama must be running:

   ```bash
   ollama pull qwen2.5:3b
   ```

3. Start the database, the API and the frontend together, then open <http://localhost:5173>:

   ```bash
   ./scripts/dev
   ```

   The first start downloads the PostgreSQL image and the embedding model (about 90 MB). Without Docker, the app falls back to a SQLite file. API docs are at <http://localhost:8000/docs>.

   To start each part in its own terminal instead:

   ```bash
   docker compose up -d db                                                     # database
   cd backend && ../.venv/bin/uvicorn app.main:app --reload --port 8000        # backend API
   npm --prefix frontend run dev                                               # frontend
   ```

4. Choose **Create an account** (any email and a password of 8 or more characters, synthetic only). On the welcome screen choose **Explore with demo data**, or set up your own profile and import [`data/demo/december.csv`](data/demo/december.csv) on the Transactions screen. Each account sees only its own data.

   Upgrading from a copy that had no sign-in? Reset the local database once, because a table gained a column: `docker compose down -v` (or delete `data/taxbuddy.db`).

| Command | What it does |
| --- | --- |
| `./scripts/test` | Backend (pytest) and frontend (Vitest) tests |
| `./scripts/lint` | ruff and the TypeScript type check |
| `./scripts/build` | Production build of the frontend |
| `./scripts/train` | Regenerate the synthetic training data and retrain the category model |

## Data

All personal and financial data is synthetic: no real names, statements or account numbers.

- **Classifier training data:** `ml/generate_data.py` writes 6,000 labelled transactions in 15 categories from 16 to 36 merchants each (seed 2026) to `ml/data/labelled_transactions.csv`. Rows imitate Canadian bank exports (payment-network prefixes such as `POS PURCHASE`, store numbers, cities, reference codes, typos), and some merchants are genuinely ambiguous (Costco sells groceries and goods). Cleaning lower-cases descriptions, drops store numbers, reference codes, payment-network words and cities, and adds a token for money in or out.
- **Noisy bank-statement dataset (Emmanuel):** `data/generate_transactions.py` and `data/clean_transactions.py` build 6,060 raw and 5,955 clean synthetic rows in 12 categories, with typos, label errors and held-out merchants ([data dictionary](data/DATA_DICTIONARY.md)). `tests/test_dataset.py` checks cleaning and that held-out merchants never reach training, and `ml/leakage_check.py` scores a simple baseline (macro F1 0.898 on familiar merchants, 0.382 on unseen ones).
- **The category model trains on both datasets.** `ml/train.py` adds Emmanuel's `train.csv` and `val.csv` (3,169 and 679 rows after cleaning) to the app's train and validation splits. His labels are mapped to the app's: `Bank Fees` → `Fees`, `Transfers` → `Transfer`, and `Utilities & Phone` split by merchant (mobile carriers, Rogers and Bell included, → `Phone`. Gas, hydro and TekSavvy internet → `Utilities`). The few `Utilities & Phone` rows from other merchants are his deliberate label errors, with no honest mapping, so they are dropped. His data has no Entertainment or Personal rows, so those still come only from the app's data. The reasons are under [Why the model trains on both datasets](#why-the-model-trains-on-both-datasets).
- **Demo profile:** `data/demo/profile.json` (accounts, six paycheques, goals and budgets) plus `evaluation/transactions.csv` (September to November) and `data/demo/december.csv` (11 rows, two from merchants the model has never seen).
- **Evaluation transactions:** `evaluation/transactions.csv` holds 38 synthetic transactions from September to November 2026. They include the QA checklist's sample purchases, subscriptions, transfers to savings and paycheques.
- **Tax documents:** 10 official pages, 9 from the Canada Revenue Agency and 1 from the Government of Ontario, listed in `data/tax_sources.json`. `python -m app.rag.ingest` saves each page's headings and paragraphs to `data/tax_docs/`, skipping navigation and page footers. Passages are split at headings, with at most 900 characters per chunk.

## Evaluation

The summary is below. How each score was measured, the model's history, every failure case and the limits of the explanations are in the [evaluation notes](TaxBuddy-Documentation/EVALUATION.md).

### Transaction category model

Full report: [`ml/reports/evaluation.md`](ml/reports/evaluation.md). The app's data is split 70/15/15 **before** any fitting, grouped by cleaned description so the same text never appears in two splits. Emmanuel's train and validation rows join training, and the test split (858 rows) is the app's own data. The model and its settings were chosen on validation macro F1, then the chosen model was refit and scored on the test split once.

| Model | Train macro F1 | Validation macro F1 | Test macro F1 |
| --- | --- | --- | --- |
| Keyword rules (baseline) | 0.578 | 0.571 | 0.562 |
| Naive Bayes, text features only (best setting) | 0.969 | 0.930 | n/a |
| Logistic Regression (best setting) | 0.980 | 0.947 | n/a |
| **Linear SVM, calibrated (chosen)** | 0.980 | **0.956** | **0.980** (accuracy 0.979) |

- **Why macro F1:** categories are imbalanced, and a rare one (Housing, Education) matters as much as Groceries. Accuracy would reward ignoring them.
- **Threshold 0.92:** the lowest confidence at which auto-filed categories were at least 95% right on merchants the model hadn't seen (5 folds over train + validation, each holding out whole merchants). That is the case the review queue exists for. On test, 89.6% of rows were auto-filed, all of them right, and every wrong prediction went to review.
- **Where it fails:** Groceries read as Shopping (7 test rows: Walmart and Costco sell both) and Entertainment as Dining (6). On merchants it has never seen, macro F1 is 0.657 on the app's data and 0.649 on Emmanuel's, which is why uncertain rows go to the user.

#### Why the model trains on both datasets

The app's generated data has clean, regular descriptions. Emmanuel's looks more like a real bank export (typos, mixed case, missing words). We trained three models the same way and scored them on the same held-out sets ([comparison](ml/reports/dataset_comparison.md)):

| Training data | App test split | App unseen merchants | Emmanuel's unseen merchants | Emmanuel's known merchants |
| --- | --- | --- | --- | --- |
| App data only (before) | 0.970 | **0.700** | 0.565 | 0.769 |
| Emmanuel's data only | 0.573 | 0.395 | 0.518 | **0.964** |
| **Both combined (in use)** | **0.980** | 0.657 | **0.649** | 0.957 |

Combined is the best on three of the four sets, and on the app's test split it sends every wrong guess to review (the app-only model sent 86.4%). The price is a lower score on the app's own unseen merchants and more rows to review. We accept that: a row in review costs one click, but a wrong category nobody sees corrupts budgets and Ask Buddy's answers.

### Agent and retrieval

20 test questions with expected answers and tools ([`evaluation/agent_questions.json`](evaluation/agent_questions.json)): 10 about spending (answers worked out by hand), 7 about tax and 3 that should get "no match". Model `qwen2.5:3b`, results in [`evaluation/results/`](evaluation/results/).

| Router prompt | Correct answers (first run) | Correct tool (first run) | Correct answers (after fixes) | Correct tool (after fixes) |
| --- | --- | --- | --- | --- |
| v1 | 16/20 | 19/20 | 17/20 | 19/20 |
| v2 | 15/20 | 20/20 | 17/20 | 20/20 |
| **v3 (in use)** | 18/20 | 20/20 | **20/20** | **20/20** |

- **Two worst failures and their fixes:** "How much did I earn in October 2026?" got "CAD 0.00" because the model sent the text "null" as a category (now read as all categories). "Which line does box 14 of my T4 go on?" got the wrong line because the rewritten question retrieved the wrong passages (retrieval now also searches with the user's own words and ranks matching box numbers higher). Both have regression tests.
- **Caveat:** the fixes were found on this same question set, so 20/20 overstates accuracy on new questions.
- **Retrieval** ([report](evaluation/results/retrieval_sentence-transformers.md)): the right official page ranks first for 6 of 7 tax questions and in the top 3 for all 7. The no-match threshold of **0.489**, chosen on a separate calibration set, sends all 3 no-match questions to "no match" before the LLM is called.

## Explainability

- **Category model:** each prediction lists the words that pushed it towards its category, with their weights, its confidence and the runner-up categories. The transaction sheet and Settings show them. For example, `INTERAC PURCHASE BURRITO BOYZ` → Dining at 97%, driven by "burrito" and the meaning of the name.
- **AI answers:** every Ask Buddy and Tax Learning Centre answer shows the tool the agent called and its one-sentence reason, the figures computed in Python, and for tax answers the official passages used, with links and similarity scores. It also says whether the model wrote the answer or a fixed sentence replaced an answer that failed a check.
- **Limits:** word weights show what the model associates with a category, not why a purchase belongs there, and the agent's reason is a plausible account, not a trace of its decision. The [evaluation notes](TaxBuddy-Documentation/EVALUATION.md#explainability) give examples.

## AI components

- **LLM and provider:** `qwen2.5:3b` running locally in [Ollama](https://ollama.com), called through the OpenAI-compatible chat API (see [ADR-0002](TaxBuddy-Documentation/adr/0002-local-llm-through-openai-compatible-api.md)). A hosted free-tier model can be swapped in through `.env`. Meta's Muse Ember (`muse-ember-1.0`, paid) is set up the same way. `.env.example` lists the four lines it needs.
- **Receipt scanning (optional):** a model that reads images (`VISION_MODEL`, e.g. Muse Ember) reads only the printed date, store and total (`prompts/receipt_extract.v1.md`). Python checks each value, the classifier suggests the category, and the user confirms before anything is saved. The photo goes to that API and is not stored. Without `VISION_MODEL` the button explains that scanning is off.
- **Embeddings:** Sentence Transformers `all-MiniLM-L6-v2`, stored in pgvector.
- **Category model:** scikit-learn with word and character TF-IDF, per-category keyword hints, money direction and amount size, and a Sentence Transformers embedding of the merchant name, with a calibrated linear SVM. Tracked in MLflow, applied to every imported row.
- **Agent steps:**
  1. The LLM chooses one tool and gives a reason.
  2. Python runs the tool.
  3. The LLM explains the result in a fixed JSON format.
  4. Python checks the answer. A finance answer that states an amount not in the computed data is replaced by a fixed sentence. A tax answer may cite only the passages it was given, and with no supporting passage the reply is "no match".
- **Prompt files** (in [prompts/](prompts/README.md), with each version's score): `router.v1.md`, `router.v2.md` and `router.v3.md` (tool choice, v3 in use), `finance_answer.v1.md`, `tax_answer.v1.md` and `tax_answer.v2.md` (v2 in use: it names the tax year a figure applies to), `receipt_extract.v1.md` (receipt scanning), and `question_rewrite.v1.md` to `question_rewrite.v3.md` (v3 in use: turns a follow-up such as "and groceries?" into a full question from the last four turns, only when there is history. On 14 test follow-ups it routes 13 correctly, v1 8 and v2 12).

| Agent tool | Purpose |
| --- | --- |
| `spending_summary` | Income, spending, surplus or deficit for a period, optionally one category, computed in Python. |
| `recurring_payments` | Subscriptions and regular bills, with their amount, schedule and next expected date. |
| `savings_suggestions` | How much the user could save each month and where: a 15% cut to discretionary categories, and reviewing non-essential recurring payments. |
| `search_tax_guidance` | Retrieve official CRA and Ontario passages, with their source links, to answer tax questions. |

## Known limits and next steps

- TaxBuddy is educational. It does not file taxes or give professional advice, and its tax scope is federal and Ontario guidance only.
- **Risk:** the LLM could state a tax rule that no official source supports. **Mitigation:** answers are built only from retrieved passages and show their sources. A question whose best passage scores below the calibrated threshold gets a "no match" reply without calling the LLM, and the model can also decline (QA-15).
- **Small local model:** `qwen2.5:3b` sometimes misreads a passage, and the citation check can't catch that. A larger or hosted model through `.env` would reduce this.
- **Close calls on the threshold:** "Maple Moon County" scores 0.484 against a threshold of 0.489, so rephrased out-of-scope questions can pass the threshold. When that happens, the answer prompt's no-match rule is the second line of defence.
- **Factual slips despite a correct citation:** asked about the T2202, the model once said the CRA issues it. The cited page says the school does. The source link lets the user check, but the citation check can't catch a misreading.
- **Audience of a source:** the official T2202 page is written for schools, not students. The Tax Learning Centre's tuition topic asks about line 32300, whose page is written for students.
- **Savings wording:** the model sometimes credits savings to "moving your surplus". The figures under "How I got this" show the real breakdown. A `finance_answer.v2` prompt that lists the parts is the next step.
- **Unseen merchants:** on stores it has never seen, macro F1 is 0.657 on the app's data and 0.649 on Emmanuel's (keyword rules 0.530 and 0.454). About two in three of Emmanuel's new-store rows go to review. Corrections are stored in `category_corrections` but not yet used for retraining.
- **Receipt photos leave the computer.** With Muse Ember they are sent to Meta's API. Real receipts can show card digits or names, so use synthetic receipts. The prompt tells the model to leave those out, and only the date, store and total come back.
- **Accounts are simple.** Sign-in uses an email and password ([ADR-0005](TaxBuddy-Documentation/adr/0005-user-accounts-with-server-side-sessions.md)). There is no email check or password reset, and the limit on failed sign-ins resets when the API restarts.
- **Easier for everyone, part 2:** text now meets WCAG AA contrast, terms are explained in plain words and the review queue asks a yes/no question. Still to do: Undo for category changes, a larger-text setting, a short first-visit tour, and a usability test with people outside the team.

## Credits

- **Frontend:** React, React Router, Vite, TypeScript, Tailwind CSS, lucide-react icons. Vitest and Testing Library.
- **Backend:** FastAPI, Pydantic, SQLAlchemy, psycopg, Uvicorn. PostgreSQL with pgvector.
- **ML and AI:** scikit-learn, MLflow, joblib, matplotlib. Sentence Transformers (`all-MiniLM-L6-v2`). Ollama with Qwen2.5 3B.
- **Data:** official pages from the Canada Revenue Agency and the Government of Ontario (reproduced for non-commercial educational use). Two synthetic transaction datasets made by the team: `ml/generate_data.py` and Emmanuel's noisy bank-statement dataset in `data/`. All personal and transaction data is synthetic.
- **AI tools:** see [AI_USE.md](AI_USE.md).

## Contributing

1. Start a branch from the latest `main`. Use a name that identifies the change, such as `nhat/qa-documentation`.
2. Commit the files for your task with a message that explains the change.
3. Open a pull request into `main`. Describe what changed and what you tested. For a UI change, include the relevant checklist IDs and a screenshot using synthetic data.
4. Ask a teammate to review the changes. Address their feedback and merge after review.
5. When a merged change affects setup, a screen or an example, update the relevant guide and link the supporting pull request or test run.

## Working with AI coding agents

Claude Code, Codex, Gemini CLI, Cursor and Copilot all follow [AGENTS.md](AGENTS.md). Project knowledge for agents is in [ai/context/](ai/context/), including the [course requirements](ai/context/requirements.md), and the gates to pass are in [ai/checklists/](ai/checklists/). Each area has its own guide for agents: [backend/AGENTS.md](backend/AGENTS.md), [frontend/AGENTS.md](frontend/AGENTS.md) and [ml/AGENTS.md](ml/AGENTS.md). Project skills in [.claude/skills/](.claude/skills/) cover adding an agent tool, a prompt version or a tax source, retraining the classifier, and the pre-demo check. When you change a command, a component or a convention, update `AGENTS.md` or `ai/context/` in the same pull request.

## Before the final demonstration

- [x] Verify the setup on a fresh clone and add the tested commands above (2026-12-09: setup twice, lint, tests and build pass on a fresh clone).
- [x] Link the implemented frontend, API, synthetic dataset and model files. Add the workflow diagram once it matches the implementation.
- [x] Add the team's measured ML and AI evaluation results and model explanations.
- [x] Link a passing CI run on `main`: [run 48348343866](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/actions/runs/48348343866) on `85a8920`.
- [ ] Update the user guide with actual screen labels and screenshots, then summarize the manual test results and remaining issues.
- [ ] Add the demo screenshot and video link, and complete [AI_USE.md](AI_USE.md).
- [ ] Prepare the team contributions slide with two or more pull requests or commits per member.
- [ ] Run the [submission checklist](ai/checklists/submission.md), which follows the grading rubric.

