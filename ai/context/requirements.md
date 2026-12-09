# Course Requirements

> The capstone's graded requirements, distilled from the course brief. Load this when
> planning what to build next, deciding whether a feature is in scope, or preparing
> the submission. The verification gate is
> [ai/checklists/submission.md](../checklists/submission.md). Deadlines: D2L
> submission 2026-12-09, live demo 2026-12-10.

The repo is graded as the product: a teammate or interviewer must be able to clone it
and run it from the README on a fresh laptop. Every team delivers a web app a real user
can click through (a clear main workflow, no login needed), a backend API that holds the
business logic, talks to the database and serves the AI features, a dataset (public or
synthetic) with a properly evaluated trained model, an LLM feature with engineered
prompts, an agent that uses tools and a RAG step, and a 3-minute recorded demo as backup.

## Required components and TaxBuddy's choice

| Component | What must be shown | TaxBuddy's choice | Status |
| --- | --- | --- | --- |
| Frontend | Web UI, ≥3 screens that call the API. A clear main workflow (no login needed) | React + Vite + Tailwind | Built, not yet merged: 9 screens in `frontend/src/pages/`. Onboarding → import → review → dashboard → Ask Buddy → Tax Centre |
| Backend API | ≥5 endpoints with input validation and clear error messages (`/health` and error logging are engineering rules below) | FastAPI + Pydantic | Built, not yet merged: 45 endpoints plus `/health`, with sign-in and per-user data (ADR-0005). Generic 500 handler logs |
| Database | Stored data plus a schema the team can explain | PostgreSQL (+ pgvector) | Built, not yet merged: 10 tables in `backend/app/db/models.py`. Docker Compose |
| ML model | Cleaning, a baseline, train vs test comparison, a justified metric and threshold | scikit-learn: rule-based baseline vs NB / LogReg / Linear SVM on TF-IDF. MLflow | Built, not yet merged: `ml/train.py`, report in `ml/reports/evaluation.md`. Used on import |
| LLM / agent | Prompts kept as files and improved over ≥3 versions. Agent chooses between ≥2 tools and shows which and why. Fixed output format. A "no match" rule. Prompts and tools documented in README | Ollama `qwen2.5:3b`. 4 tools (spending summary, recurring payments, savings suggestions, tax search). Router v1 to v3 | Built, not yet merged: `backend/app/agent/`. UI shows tool, reason and sources |
| RAG | Answers from the team's own documents with a visible source per answer (can be an agent tool) | Sentence Transformers over 10 official CRA/Ontario pages in pgvector | Built, not yet merged: `backend/app/rag/`, pgvector live, in-memory on SQLite |
| Alerts / automation | One real integration, e.g. Slack webhook or scheduled job | Scheduled job: budget, subscription or GIC maturity alerts | Built, not yet merged: `backend/app/jobs/alerts.py`, hourly in the API process and as a CLI |
| Run locally | Full system from README in a few commands on a fresh laptop. Venv + `requirements.txt`. Docker allowed but not required | `./scripts/setup` then `./scripts/dev` | Scripts done. Fresh-laptop test pending |
| Git, tests, secrets | Branches and PRs. ≥8 automated tests in CI. No keys in the repo or its history | pytest + Vitest + GitHub Actions. `.env` / `.env.example` | 171 pytest tests (+1 pgvector test that needs a database) and 45 Vitest tests pass locally (2026-12-08). CI workflow enabled but not yet run on GitHub |
| Cloud (optional, bonus) | Public URL that stays up for demo day | Not planned | n/a |

Update the Status column as work merges. Nothing counts as done until it is merged to `main` through a reviewed PR.

## Engineering rules

- Work in branches. Merge through pull requests. **Every student** must have commits
  and at least one reviewed PR.
- Secrets live in environment variables. A key found anywhere in Git history costs
  marks, even if deleted later.
- Log errors. Expose `/health`.
- If an AI answer can be wrong, the UI shows where it came from or how sure it is.

## The three graded must-haves

Each must appear in the README, the slides **and** the live demo.

| Must-have | ML model | LLM and agent |
| --- | --- | --- |
| Evaluation | Baseline. Train vs test comparison. A metric that fits the problem (e.g. precision, recall or F1). TaxBuddy uses macro F1. A justified threshold. Error analysis (confusion matrix, where it fails) | 15 to 20 test questions with expected answers. Report how many were right, how often the right tool was picked, and the two worst failures with their fixes |
| Explainability | Which features drive predictions (feature importance or SHAP). 2 to 3 example predictions explained in plain words | UI shows the sources used, which tool the agent called and why. State where the explanation could mislead |
| Workflow diagram | One diagram of the full system: user, frontend, API, DB, ML model, LLM and agent, tools, response. Include the data and training flow | Mark which step is the LLM, which are tools, and where the user approves an action |

## What must be in the repo

| Item | Contents |
| --- | --- |
| `README.md` | Sections listed below |
| Source code | Clear folders for frontend, backend API, and ML code or notebooks |
| `prompts/` | Every LLM prompt as its own file, so versions can be compared |
| `tests/` + CI | ≥8 automated tests and a GitHub Actions workflow that runs them |
| Setup files | `requirements.txt`, frontend `package.json`, `.env.example` with fake values, `.gitignore` |
| Data | A small sample or synthetic dataset, or a script that downloads it. No personal data |
| `AI_USE.md` | AI tools used and for what. One case where the AI was wrong and how it was caught |
| Git history | Branches and merged PRs from every member. No secrets in any commit |

### README sections (about two pages, bullets and tables over paragraphs)

1. Title and three-sentence summary: what it does, who it helps
2. Demo: one screenshot and the 3-minute demo video link
3. Team: names and roles
4. Workflow diagram
5. How to run: prerequisites, install, creating `.env` from `.env.example`,
   commands to start backend and frontend (tested on a fresh laptop)
6. Data: source, size, cleaning steps in two or three lines
7. Evaluation: model results table, chosen threshold and why, agent test results
8. Explainability: what drives predictions. How the UI explains AI answers
9. AI components: LLM and provider, list of prompt files, table of agent tools
   (name and one-line purpose)
10. Known limits and next steps, including one risk and how it was reduced
11. Credits: libraries, datasets, AI tools (details in `AI_USE.md`)

## Presentation (12 minutes of demo and slides, then Q&A, up to 10 to 12 slides)

Problem and user · live demo of the main workflow ending with the AI feature (backup
recording ready) · architecture via the workflow diagram · AI results (metrics,
threshold, error analysis, agent test questions, explainability, why the agent chose
each tool) · challenges, one risk, next steps · **team contributions slide** (member,
role, two or three things they built, links to ≥2 PRs or commits each). The slide is
checked against Git history. A claim the history doesn't support counts against the
team. Every member speaks and must be able to answer questions about any part.

## Rubric (100 marks)

The product and the AI are worth 45 marks together.

| Criterion | Marks | Strong (top band) | Partial (middle band) | Weak (low band) |
| --- | ---: | --- | --- | --- |
| 1. Working end-to-end product | 25 | Frontend, API, database and AI feature work together on a real workflow. Solves the stated problem. Handles bad input without crashing | Most parts work, but one is mocked, broken or disconnected. The workflow is hard to follow | Parts exist separately, or the demo needs manual fixes to run |
| 2. Engineering quality and documentation | 20 | Runs from the README on a fresh laptop. Clean repo, PRs, ≥8 passing tests in CI, no secrets, clear README and a workflow diagram of the whole system | Runs with extra steps. Few tests, thin README, or messy Git history | Doesn't run from the README, no tests, or a secret in the repo history |
| 3. AI evaluation, explainability and responsible use | 20 | Sound cleaning, no leakage, baseline, train vs test check, justified metric and threshold. Prompts improved over versions, sensible tool choice, RAG with sources and a no-match rule. Explains predictions (e.g. SHAP or feature importance) and why the agent chose each tool. Names a risk and a fix | Model works but the threshold or metric is weakly justified, or the LLM feature has no guardrails | Model chosen on test data, overfit or leaking, or AI answers can't be traced to sources |
| 4. Live demo and presentation | 20 | Clear story in 12 minutes, the demo runs live, architecture explained simply, every member speaks and answers questions well | Mostly clear, but over time, rushed demo, or a few members carry the Q&A | Hard to follow, demo fails with no backup, or members can't explain their own project |
| 5. Team participation and contribution | 15 | Every member shows regular commits and reviewed PRs, attended check-ins, strong peer ratings | Uneven contribution, or one member depends on others | Little or no visible contribution, or serious peer concerns |

**Bonus (up to 3, capped at 100):** cloud deployment that stays up for demo day, a
Docker setup, a measured monitoring view, or a short write-up of an AI failure case
and its fix.
