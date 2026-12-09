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
    clf -->|confidence ≥ 0.91| filed[Category filed]
    clf -->|below 0.91| review{{User confirms or corrects}}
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

1. Install the Python and npm dependencies, and create `.env` from `.env.example` (its values work as they are for a local run):

   ```bash
   ./scripts/setup
   ```

2. Download the language model (1.9 GB, once). Ollama must be running:

   ```bash
   ollama pull qwen2.5:3b
   ```

3. Start the database, the API and the frontend together, then open <http://localhost:5173>:

   ```bash
   ./scripts/dev
   ```

   The first start downloads the PostgreSQL image and the embedding model (about 90 MB). Without Docker, the app falls back to a SQLite file. API docs are at <http://localhost:8000/docs>.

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
- **Noisy bank-statement dataset (Emmanuel):** `data/generate_transactions.py` and `data/clean_transactions.py` build 6,060 raw and 5,955 clean synthetic rows in 12 categories, with typos, label errors and held-out merchants ([data dictionary](data/DATA_DICTIONARY.md)). `tests/test_dataset.py` checks cleaning and that held-out merchants never reach training, and `ml/leakage_check.py` scores a simple baseline (macro F1 0.898 on familiar merchants, 0.382 on unseen ones). The app's model still trains on `ml/generate_data.py`, because the category lists differ: this dataset's `Transfers`, `Bank Fees` and `Utilities & Phone` are the app's `Transfer`, `Fees`, and `Utilities` plus `Phone`.
- **Demo profile:** `data/demo/profile.json` (accounts, six paycheques, goals and budgets) plus `evaluation/transactions.csv` (September to November) and `data/demo/december.csv` (11 rows, two from merchants the model has never seen).
- **Evaluation transactions:** `evaluation/transactions.csv` holds 38 synthetic transactions from September to November 2026. They include the QA checklist's sample purchases, subscriptions, transfers to savings and paycheques.
- **Tax documents:** 10 official pages, 9 from the Canada Revenue Agency and 1 from the Government of Ontario, listed in `data/tax_sources.json`. `python -m app.rag.ingest` saves each page's headings and paragraphs to `data/tax_docs/`, skipping navigation and page footers. Passages are split at headings, with at most 900 characters per chunk.

## Evaluation

### Transaction category model

Full report: [`ml/reports/evaluation.md`](ml/reports/evaluation.md). The data is split 70/15/15 **before** any fitting (TF-IDF included), grouped by cleaned description so the same text never appears in two splits. Models and settings were chosen on validation macro F1. The chosen model was refit on train + validation and scored on the test split once. Features: word and character TF-IDF, one keyword hint per category ("rent", "college", "barber"…) that gives the model the baseline's knowledge, a token for money in or out and the amount's size, and the meaning of the merchant name, as a Sentence Transformers embedding (`all-MiniLM-L6-v2`, the Tax Learning Centre's model, [ADR-0004](TaxBuddy-Documentation/adr/0004-classifier-uses-sentence-embeddings.md)).

| Model | Train macro F1 | Validation macro F1 | Test macro F1 |
| --- | --- | --- | --- |
| Keyword rules (baseline) | 0.614 | 0.629 | 0.562 |
| Naive Bayes, text features only (best setting) | 0.997 | 0.912 | n/a |
| Logistic Regression (best setting) | 0.998 | 0.979 | n/a |
| **Linear SVM, calibrated (chosen)** | 0.998 | **0.982** | **0.970** (accuracy 0.974) |

- **Why macro F1:** categories are imbalanced, and a rare one (Housing, Education) matters as much as Groceries. Accuracy would reward ignoring them.
- **Threshold 0.91:** chosen on unseen merchants, the case the review queue exists for. Five folds over train + validation each hold out whole merchants. 0.91 is the lowest confidence at which those auto-filed predictions were at least 95% right (95.3% right, 49.0% auto-filed). On test, 90.1% were auto-filed and 99.6% of those were right. 86.4% of wrong predictions went to review. Below 0.91 the category is only a suggestion.
- **Fit:** training macro F1 is 0.997, so the model memorizes the merchants it has seen. Test rows share merchants with training (other cities or spellings), so the 0.970 test score overstates accuracy on new stores. The unseen-merchant figure below is the one to expect.
- **How we got here (2026-12-07):** adding the Personal category first gave test macro F1 0.843 and a threshold of 0.21 that sent no wrong prediction to review. We added keyword hints and moved the threshold choice to unseen merchants (test 0.990, unseen merchants 0.758, on that data). We then doubled the data to 6,000 rows with 16 to 36 merchants per category, which made it harder (the keyword rules fell from 0.818 to 0.562 on test), and added the amount-size token and name embeddings. Each change was decided on validation and on train-only folds that hold out merchants. On those folds unseen-merchant macro F1 went 0.667 → 0.728 (amount) → 0.811 (embeddings). The final test split is new rows, scored once, but earlier test results shaped which weaknesses we worked on, so a fresh test set would still give a cleaner score.
- **Where it fails:** Education read as Shopping (9 test rows, Education F1 0.74, the weakest class), Groceries as Shopping (7: Walmart and Costco sell both) and Entertainment as Dining (4). On a stress test of 878 rows from merchants it never saw, macro F1 is 0.700, against the keyword rules' 0.530. Uncertain rows go to the user.

### Agent and retrieval

The agent was tested on 20 questions with expected answers and expected tools ([`evaluation/agent_questions.json`](evaluation/agent_questions.json)): 10 about spending, 7 about tax and 3 that should get "no match". The finance answers were worked out by hand from 38 synthetic transactions. The model is `qwen2.5:3b`, and results are in [`evaluation/results/`](evaluation/results/).

| Router prompt | Correct answers (first run) | Correct tool (first run) | Correct answers (after fixes) | Correct tool (after fixes) |
| --- | --- | --- | --- | --- |
| v1 | 16/20 | 19/20 | 17/20 | 19/20 |
| v2 | 15/20 | 20/20 | 17/20 | 20/20 |
| **v3 (in use)** | 18/20 | 20/20 | **20/20** | **20/20** |

**Two worst failures (v3, first run) and their fixes:**

1. **"How much did I earn in October 2026?" answered "CAD 0.00".** The model sent `"category": "null"` as text. The tool searched for a category called "null" and found nothing. The number check didn't catch it because 0.00 really was in the computed data. **Fix:** placeholder values such as "null" and "all" now mean all categories (`backend/app/agent/tools.py`), with a regression test.
2. **"Which line does box 14 of my T4 go on?" answered "line 34", with a CRA citation.** v3 rewrote the question as "What does box 14 of my T4 slip go on?". That wording retrieved passages that only mention box 14 in passing, so the model answered from the wrong box. **Fix:** retrieval now searches with both the rewrite and the user's own question, and ranks passages that contain the question's form and box numbers higher (`backend/app/rag/retriever.py`), with regression tests.

The fixes were found on this same question set, so 20/20 overstates accuracy on new questions. A fresh question set is needed for an unbiased score. Each version was run once at temperature 0.

**Retrieval** ([report](evaluation/results/retrieval_sentence-transformers.md)):

- The correct official page ranks first for 6 of 7 tax questions and in the top 3 for all 7.
- The no-match threshold of **0.489** was chosen on a separate set of 8 in-scope and 8 out-of-scope questions ([`retrieval_calibration.json`](evaluation/retrieval_calibration.json)), where it classifies 15 of 16 correctly.
- All 3 no-match test questions fall below it, so they get "no match" before the LLM is called.

## Explainability

- **Category model:** each prediction lists the words that pushed it towards its category, with their weights (character patterns are credited to the words they occur in), plus its confidence and the runner-up categories. The transaction sheet and Settings show them. Three examples from the test run:
  - `INTERAC PURCHASE BURRITO BOYZ` → Dining at 99%, driven by the meaning of the name and "burrito". Right.
  - `CONTACTLESS Demo Beauty Bar #425` → Personal at 75%, so it went to review. Right, but "bar" also suggests Dining.
  - `WALMART`, CAD 151.88 → Shopping at 98%, but it was groceries. Walmart sells both, and the model was confidently wrong: a threshold can't catch every mistake.
- **Where the model's explanation can mislead:** the word weights show what the model associates with a category, not why a purchase belongs there. A new store that shares a word with a known one can inherit its category. "Meaning of the name" adds up the embedding's whole contribution and can't be broken down into words, so that part can't be checked.
- **AI answers:** every response from `POST /agent/ask` includes the tool the agent called, its one-sentence reason, the figures computed in Python (`data`), and, for tax answers, the official passages it used with their links and similarity scores. `explanation_source` says whether the model wrote the answer or a fixed sentence was used because the model's answer failed a check.
- **Where this can mislead:**
  - The reason is written by the model when it picks a tool. It is a plausible account, not a trace of how the model decided.
  - A cited passage supports the answer as a whole, not each sentence of it.
  - The similarity score shows how close a passage is to the question, not how correct the answer is.
  - The number check confirms that every amount the model states was computed in Python. It can't confirm what the model says an amount is made of. Asked "How much could I save each month?", the model correctly said CAD 85.09, but credited part of it to "moving your monthly surplus". In fact the 85.09 comes from Dining and Shopping cuts plus three subscriptions. The `data` field shows the true breakdown. A second version of `finance_answer` should make the model list the parts.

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
- **Unseen merchants:** on stores it has never seen, macro F1 is 0.700 (keyword rules 0.530), and about half of new-store rows go to review. Corrections are stored in `category_corrections` but not yet used for retraining.
- **Receipt photos leave the computer.** With Muse Ember they are sent to Meta's API. Real receipts can show card digits or names, so use synthetic receipts. The prompt tells the model to leave those out, and only the date, store and total come back.
- **Accounts are simple.** Sign-in uses an email and password ([ADR-0005](TaxBuddy-Documentation/adr/0005-user-accounts-with-server-side-sessions.md)). There is no email check or password reset, and the limit on failed sign-ins resets when the API restarts.
- **Easier for everyone, part 2:** text now meets WCAG AA contrast, terms are explained in plain words and the review queue asks a yes/no question. Still to do: Undo for category changes, a larger-text setting, a short first-visit tour, and a usability test with people outside the team.

## Credits

- **Frontend:** React, React Router, Vite, TypeScript, Tailwind CSS, lucide-react icons. Vitest and Testing Library.
- **Backend:** FastAPI, Pydantic, SQLAlchemy, psycopg, Uvicorn. PostgreSQL with pgvector.
- **ML and AI:** scikit-learn, MLflow, joblib, matplotlib. Sentence Transformers (`all-MiniLM-L6-v2`). Ollama with Qwen2.5 3B.
- **Data:** official pages from the Canada Revenue Agency and the Government of Ontario (reproduced for non-commercial educational use). All personal and transaction data is synthetic.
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

- [ ] Verify the setup on a fresh clone and add the tested commands above.
- [x] Link the implemented frontend, API, synthetic dataset and model files. Add the workflow diagram once it matches the implementation.
- [x] Add the team's measured ML and AI evaluation results and model explanations.
- [ ] Link a passing CI run on `main`.
- [ ] Update the user guide with actual screen labels and screenshots, then summarize the manual test results and remaining issues.
- [ ] Add the demo screenshot and video link, and complete [AI_USE.md](AI_USE.md).
- [ ] Prepare the team contributions slide with two or more pull requests or commits per member.
- [ ] Run the [submission checklist](ai/checklists/submission.md), which follows the grading rubric.

