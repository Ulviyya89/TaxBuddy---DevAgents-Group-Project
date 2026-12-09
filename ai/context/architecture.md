# Architecture

> Agent-facing map of how the system fits together. Load this when a change spans
> modules, adds a dependency, or touches infrastructure. Keep it current: updating
> this file is part of the definition of done for architectural changes.

**Status: built.** Every component in the [project proposal](../../DevAgents_proposal.pdf)
exists and runs locally with `./scripts/dev`. Each area has its own `AGENTS.md`
(`backend/`, `frontend/`, `ml/`) with the details an agent needs to work there.

## System overview

TaxBuddy is a locally run web app: a React single-page frontend calls a FastAPI
backend, which stores one synthetic profile's finances in PostgreSQL. Two AI paths sit
behind the API. **Ask Buddy** sends a question to an LLM agent that picks one Python
tool, runs it over the user's records, and has the LLM explain the computed result.
The **Tax Learning Centre** retrieves official tax passages from pgvector and has the
LLM answer only from them, with visible links. A separate ML pipeline trains the
transaction category classifier (tracked in MLflow). The backend loads the saved model
and uses it on every CSV import.

```
[React UI :5173] ──/api proxy──▶ [FastAPI + Pydantic :8000] ──▶ [PostgreSQL + pgvector :5433]
                                   │
                                   ├─ CSV import → clean → classify (ML model) → low confidence? → review queue
                                   │                                                    └─ USER confirms/corrects ✔
                                   ├─ Ask Buddy: LLM picks a tool → Python tool computes → LLM explains → Python guard
                                   ├─ Tax Centre: LLM picks tax search → retriever (pgvector) → LLM answers from passages → citations
                                   └─ scheduled job (asyncio, hourly) → budget / subscription / GIC alerts
[ml/: app + Emmanuel's synthetic data → TF-IDF → baseline vs NB/LogReg/SVM → threshold → MLflow] → ml/artifacts/ → backend
```

**LLM steps:** the router choosing a tool (`prompts/router.v*.md`) and the final
explanation (`finance_answer.v1.md`, `tax_answer.v2.md`), plus reading a receipt photo
(`receipt_extract.v1.md`, only with `VISION_MODEL`) and rewriting a follow-up question
from the chat history (`question_rewrite.v3.md`, only when history is sent). Everything else, every
figure included, is deterministic Python. **User approval point:** a category the model
wasn't confident about is only a suggestion until the user confirms or corrects it in
the review queue. A scanned receipt is only a draft until the user checks it and saves it.

## Repository layout

| Folder or file | Holds |
| --- | --- |
| `frontend/` | React 19 + Vite + Tailwind v4 + TypeScript app. Vitest tests beside the code |
| `backend/app/` | FastAPI app, database, CSV import, alerts job, finance engine, agent, RAG, ML inference |
| `ml/` | `generate_data.py` (synthetic labelled data), `train.py` (trains on that plus Emmanuel's `data/processed/`: model comparison, threshold, MLflow), `compare_datasets.py`, `artifacts/` (model + model card), `reports/` |
| `prompts/` | Every LLM prompt as a versioned file |
| `tests/` | pytest suite (`pytest.ini` puts `backend/` on the path) |
| `data/` | `tax_sources.json` + `tax_docs/` (official pages), `demo/` (synthetic demo profile and a December CSV to import) |
| `evaluation/` | Agent test set, retrieval calibration set, synthetic eval transactions, `results/` |
| `docker-compose.yml` | PostgreSQL 17 + pgvector on port 5433 |

## Components

| Component | Path | Responsibility | Talks to |
| --- | --- | --- | --- |
| Frontend | `frontend/src/` (`pages/`, `components/`, `lib/api.ts`) | Onboarding, dashboard, transactions (import, review, correct), accounts, paycheques, savings & goals, Ask Buddy, Tax Learning Centre, settings (model card, live AI status) | API |
| API | `backend/app/main.py`. Routers in `backend/app/api/*_routes.py`. Pydantic schemas in `api/schemas.py` | 45 endpoints plus `/health`, every personal-data route behind a sign-in (`app/auth/`, ADR-0005). Validation with clear messages. Generic 500 handler that logs | DB, engine, agent, classifier |
| Database | `backend/app/db/` (`models.py`, `database.py`, `source.py`, `demo.py`) | SQLAlchemy 2 models: users and sessions, profile, accounts, import batches, transactions, category corrections, paycheques, goals, budgets, alerts, agent logs. Money in integer cents. `create_all` at startup (no migrations) | PostgreSQL, SQLite in tests |
| CSV import | `backend/app/imports/csv_import.py` | Header aliases, date-format detection, money parsing, per-row errors, SHA-256 fingerprints for duplicates, categorize each row | DB, classifier |
| Receipt scan | `backend/app/imports/receipt.py`, `POST /transactions/receipt` and `POST /transactions` | Vision model (`VISION_MODEL`) reads date, store and total. Python checks them (file type by bytes, total 0 to 99,999.99, no future date). Returns a draft, never saves. The user saves it | Vision LLM, classifier, DB |
| Financial calculation engine | `backend/app/finance/` | Spending summaries, transfer detection, recurring payments, savings suggestions. The only source of numbers. Reads a `TransactionSource` (the DB in the app, CSV in evaluation) | n/a |
| ML classifier | `ml/train.py` (training), `backend/app/ml/` (features, inference, explanations) | TF-IDF + keyword hints + amount size + merchant-name embedding (ADR-0004) + calibrated linear SVM. Confidence threshold (chosen on unseen merchants) sends uncertain rows to review. Per-word explanations | MLflow, artifacts |
| Agent and tools | `backend/app/agent/`, `backend/app/llm/client.py`, `prompts/` | Route (LLM) → run one of 4 tools (Python) → explain (LLM) → guard numbers and citations (Python). Fixed `AgentResponse`. No-match rule. Each answer logged to `agent_logs` | Engine, retriever, LLM |
| Retriever (RAG) | `backend/app/rag/` | Ingest official pages, chunk by heading, embed with Sentence Transformers, cosine search with a calibrated no-match threshold. pgvector on PostgreSQL, in-memory otherwise | DB |
| Scheduled job | `backend/app/jobs/alerts.py` (started in `main.py`'s lifespan) | Budget (≥80% / ≥100%), subscriptions due within 7 days, GICs maturing within 30 days. Idempotent via `dedupe_key` | DB |
| AI evaluation | `backend/app/evaluation/run_agent_eval.py`, `run_receipt_eval.py`, `cost.py` | 20-question agent test set per prompt version and model. Retrieval hit@k and threshold calibration. 8 synthetic receipts (`make_receipts.py`). Paid runs stop at `--max-cost` (USD 2.00) | Agent, retriever, vision LLM |
| Wiring | `backend/app/services.py` | Builds and caches the retriever, classifier, categorizer and transaction source from env vars | All of the above |

## External dependencies

| Dependency | Used for | If it's down |
| --- | --- | --- |
| PostgreSQL + pgvector (Docker, `docker-compose.yml`) | All app data, tax-passage embeddings | `./scripts/dev` falls back to SQLite `data/taxbuddy.db` with an in-memory index when Docker isn't running |
| LLM: Ollama `qwen2.5:3b` locally by default ([ADR-0002](../../TaxBuddy-Documentation/adr/0002-local-llm-through-openai-compatible-api.md)) | Tool choice, explanations | `/agent/ask` returns `status: "error"` with a readable message. Settings shows "Not reachable". Everything else works |
| Sentence Transformers `all-MiniLM-L6-v2` (~90 MB, first run) | Embedding tax passages and questions | Set `EMBEDDER=hashing` for a lower-quality offline fallback |
| MLflow (local sqlite store `ml/mlflow.db`) | Experiment tracking during `./scripts/train` | Training isn't logged. The app is unaffected |
| Official CRA / Ontario pages | Source documents and citation links | Saved copies in `data/tax_docs/` still serve answers |

## Invariants

- Only synthetic personal and financial data, anywhere: fixtures, seeds, screenshots, logs.
- A signed-in user reads and changes only their own profile's rows. Another user's row
  answers 404. Ask Buddy and the alerts job see one profile's transactions at a time.
- Numbers shown to the user (totals, deductions, savings) are computed by Python.
  The LLM explains them and never calculates or alters them. The agent's guard
  replaces an explanation whose figures don't match the tool's output.
- A tax answer is built only from retrieved passages and links to its source. With no
  passage above the threshold it says so and gives no rule or citation.
- A category the model wasn't confident about (`needs_review`) counts as uncategorized
  in every calculation until the user confirms it.
- A correction updates the row in place (and is recorded in `category_corrections`).
  Re-importing the same CSV never double-counts a transaction.
- Every AI answer in the UI shows where it came from: the tool and why (LLM), what
  Python calculated or which passages were found, and who wrote the explanation.
- `/health` answers, and errors are logged rather than shown as stack traces.

## Why it's this way

Architectural decisions and their reasoning live in
[TaxBuddy-Documentation/adr/](../../TaxBuddy-Documentation/adr/). Before proposing a
structural change, check whether an ADR already decided against it.
