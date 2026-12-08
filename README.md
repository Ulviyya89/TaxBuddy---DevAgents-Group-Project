# TaxBuddy

TaxBuddy is an AI-powered personal finance and tax education app built by DevAgents. It helps users track spending, understand paycheques, and find answers to federal and Ontario tax questions with links to official sources.

## Project overview

Our intended users include newcomers, international students and young workers in Ontario. For example, a student could import a synthetic bank statement, check how much they spent on groceries, then ask what a T2202 is and open the government source behind the answer. The capstone uses synthetic personal and financial data. Its tax features are educational.

| Planned feature | What the user should be able to do |
| --- | --- |
| Dashboard | See income, expenses and the monthly surplus or deficit in one place. |
| Transaction review | Import a CSV, check suggested categories, correct a label and review possible duplicates. |
| Accounts, paycheques and savings | Track balances, paycheque deductions, savings goals and guaranteed investment certificates (GICs). |
| Ask Buddy | Ask a spending question in plain language and receive an explanation based on recorded transactions and Python calculations. |
| Tax Learning Centre | Ask a federal or Ontario tax question and follow a visible citation to the relevant CRA or Ontario government source. |

## Documentation

| Start here | When to use it |
| --- | --- |
| [Project proposal](DevAgents_proposal.pdf) | Read the original scope, technical plan and evaluation targets. |
| [User guide](TaxBuddy-Documentation/USER_GUIDE.md) | Walk through a sample transaction import, spending question and tax question. |
| [Manual QA checklist](TaxBuddy-Documentation/qa/TEST_CHECKLIST.md) | Test a specific build and record actual results and evidence. |
| [Bug report template](TaxBuddy-Documentation/qa/BUG_REPORT_TEMPLATE.md) | Report a reproducible problem and record the outcome of a retest. |

## Team responsibilities

This table follows the team's updated division of work.

| Member | Primary contribution |
| --- | --- |
| Divine | UI/UX, dashboard, navigation, reusable components, onboarding and settings |
| Emmanuel | Synthetic transaction data, category labels, data quality checks and ML testing support |
| Ulviyya Rahimova | Manual QA, test scenarios, bug reports with screenshots, user documentation and tax source-link checks |
| Motunrayo | Transaction review, accounts, paycheques, savings/GICs, visualizations, Ask Buddy interface and frontend/API integration |
| Nhat (Nguyen Minh Nhat) | Tax document retrieval, citations, LLM and agent tools, retrieval accuracy and tool-selection evaluation |

## What is available to review

**Repository snapshot, December 8, 2026.** At the time of review, `main` held the proposal and QA documentation, including [Ulviyya’s merged README fix](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/pull/1). The two implementation branches below both started from that version of `main`. The team table above lists responsibilities. The evidence below identifies what each published branch contains.

| Contribution | Available in GitHub | What we could verify |
| --- | --- | --- |
| Emmanuel’s synthetic transaction dataset | [Open PR #2](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/pull/2) · [data dictionary](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/a19bc2f2a45487a6c591e5121aca809adabf15d7/data/DATA_DICTIONARY.md) | Noisy bank descriptions, label errors, cleaning, 12 categories, and separate tests for familiar and unseen merchants. Rebuilding produced 6,060 raw rows and 5,955 clean rows. All seven dataset tests passed locally on the rebuilt data. |
| Nhat’s application and analytics | [Application snapshot](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/tree/cbf1cbfa4263c85da188595622bf0bff44a5f6e6) · [technical README](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/README.md) | The branch contains React screens, a FastAPI backend, CSV import, financial calculations, receipt scanning, a category classifier, Ask Buddy, and retrieval from official tax documents. The code and reports were on the branch, awaiting integration into `main`. |
| Divine and Motunrayo’s assigned frontend work | [Published branches](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/branches) | The application snapshot includes dashboard, navigation, financial screens and API calls. The published history did not identify separate commits from Divine or Motunrayo. Their individual contributions can be linked when confirmed. |

### Reading the evaluation results

| Run | Reported result | What it measures |
| --- | --- | --- |
| [Emmanuel’s logistic regression baseline](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/a19bc2f2a45487a6c591e5121aca809adabf15d7/ml/reports/leakage_check.json) | Macro F1 **0.898** on familiar merchants and **0.382** on unseen merchants | Held-out stores in Emmanuel’s 12-category dataset were much harder to classify. |
| [Nhat’s calibrated linear SVM](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/ml/reports/evaluation.md) | Macro F1 **0.970** on its test split and **0.700** on its unseen-merchant stress test | The app model used a separate 15-category dataset. The two branches’ scores come from different test sets. |
| [Ask Buddy evaluation](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/evaluation/results/agent_router.v3.md) | Router v3 selected the expected tool and produced the expected answer on **20/20** evaluation questions after fixes | The team used those questions during debugging. A fresh question set is needed to estimate performance on new questions. |

For integration, the category lists need an explicit mapping. For example, Emmanuel’s data uses `Transfers` and `Bank Fees`, while the app accepts `Transfer` and `Fees`. The dataset combines `Utilities & Phone` and the app has separate categories for them. The [November QA sample](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/a19bc2f2a45487a6c591e5121aca809adabf15d7/data/samples/qa_sample_november_2026.csv) uses `Groceries` and `Transport`, which both branches recognize. [Application category list](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/backend/app/categories.py).

## Run the application branch

For the reviewed build, use a new checkout of Nhat’s branch. The repository’s setup scripts expect a Unix-style Python virtual environment. On Windows, run the following in **WSL**. The branch lists Python 3.11+, Node.js 20.19+, Docker for PostgreSQL/pgvector, and Ollama for the local language model.

```bash
git clone --branch nhat/analytics-ai https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project.git TaxBuddy-app
cd TaxBuddy-app
./scripts/setup
ollama pull qwen2.5:3b
./scripts/dev
```

Start Ollama before pulling the model. Open the app at `http://localhost:5173` and the API documentation at `http://localhost:8000/docs`. The development script falls back to SQLite and in-memory retrieval storage when Docker is unavailable. These are the branch’s launch instructions. The [QA checklist](TaxBuddy-Documentation/qa/TEST_CHECKLIST.md) records which components were exercised locally and which browser scenarios still need a run. [Setup script](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/scripts/setup) · [Development script](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/scripts/dev).

## Contributing

1. Start a branch from the latest `main`. Use a name that identifies the change, such as `ulviyya/qa-documentation`.
2. Commit the files for your task with a message that explains the change.
3. Open a pull request into `main`. Describe what changed and what you tested. For a UI change, include the relevant checklist IDs and a screenshot using synthetic data.
4. Ask a teammate to review the changes. Address their feedback and merge after review.
5. When a merged change affects setup, a screen or an example, update the relevant guide and link the supporting pull request or test run.

## Before the final demonstration

- [ ] Run the final merged app from a fresh clone and confirm the launch instructions.
- [ ] After integration, point readers to the merged frontend, API, dataset, model and workflow diagram.
- [ ] Confirm the final model and dataset used together, retain their evaluation reports and link the integrated CI run.
- [ ] Update the user guide with actual screen labels and screenshots, then summarize the manual test results and remaining issues.

