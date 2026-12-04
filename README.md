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
| [User guide](docs/USER_GUIDE.md) | Walk through a sample transaction import, spending question and tax question. |
| [Manual QA checklist](docs/qa/TEST_CHECKLIST.md) | Test a specific build and record actual results and evidence. |
| [Bug report template](docs/qa/BUG_REPORT_TEMPLATE.md) | Report a reproducible problem and record the outcome of a retest. |

## Team responsibilities

This table follows the team's updated division of work.

| Member | Primary contribution |
| --- | --- |
| Divine | UI/UX, dashboard, navigation, reusable components, onboarding and settings |
| Emmanuel | Synthetic transaction data, category labels, data quality checks and ML testing support |
| Ulviyya Rahimova | Manual QA, test scenarios, bug reports with screenshots, user documentation and tax source-link checks |
| Motunrayo | Transaction review, accounts, paycheques, savings/GICs, visualizations, Ask Buddy interface and frontend/API integration |
| Natha | Tax document retrieval, citations, LLM and agent tools, retrieval accuracy and tool-selection evaluation |

## Local setup

Setup instructions are pending the first runnable build. Once the frontend and backend are merged, this section will give a new contributor the exact prerequisites, environment variables, database setup, sample data, launch commands and local app address. The setup is ready to publish when another teammate can follow it from a fresh clone and reach the dashboard.

The proposed stack is React, Vite and Tailwind CSS for the interface, FastAPI and PostgreSQL for application data, MLflow for transaction-classification experiments, and Sentence Transformers with pgvector for tax document retrieval.

## Contributing

1. Start a branch from the latest `main`. Use a name that identifies the change, such as `ulviyya/qa-documentation`.
2. Commit the files for your task with a message that explains the change.
3. Open a pull request into `main`. Describe what changed and what you tested. For a UI change, include the relevant checklist IDs and a screenshot using synthetic data.
4. Ask a teammate to review the changes. Address their feedback and merge after review.
5. When a merged change affects setup, a screen or an example, update the relevant guide and link the supporting pull request or test run.

## Before the final demonstration

- [ ] Verify the setup on a fresh clone and add the tested commands above.
- [ ] Link the implemented frontend, API, synthetic dataset and model files. Add the workflow diagram once it matches the implementation.
- [ ] Add the team's measured ML and AI evaluation results, model explanations and CI test run.
- [ ] Update the user guide with actual screen labels and screenshots, then summarize the manual test results and remaining issues.

The team scheduled feature freeze for **December 3, 2026**, final documentation and slides for **December 9**, and the live demonstration for **December 10**.
