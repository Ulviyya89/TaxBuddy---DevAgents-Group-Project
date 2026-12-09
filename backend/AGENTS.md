# backend/: agent guide

FastAPI app for TaxBuddy: database, CSV import, alerts job, the calculation engine, the
agent with its tools, RAG over official tax pages, and ML inference. The root
[AGENTS.md](../AGENTS.md) applies here too. This file adds what you need inside `backend/`.

## Map

| Package | Owns | Start reading at |
| --- | --- | --- |
| `app/api/` | HTTP routes (one router per area) and Pydantic schemas | `schemas.py`, then the `*_routes.py` you need |
| `app/db/` | SQLAlchemy models, engine/session, demo seed, DB → engine adapter | `models.py`, `source.py` |
| `app/imports/` | Bank CSV parsing, duplicate fingerprints, categorize on import | `csv_import.py` (`parse_bank_csv`, `import_rows`) |
| `app/jobs/` | Scheduled alerts (budget, subscription, GIC) | `alerts.py` (`generate_alerts`) |
| `app/finance/` | Calculation engine: the only source of figures | `__init__.py` exports |
| `app/agent/` | Route (LLM) → tool (Python) → explain (LLM) → guard (Python) | `agent.py` (`Agent.ask`), `tools.py` (`build_tools`) |
| `app/llm/` | OpenAI-compatible chat client (Ollama by default) | `client.py` |
| `app/rag/` | Official-page ingestion, chunking, embeddings, vector stores, retriever | `retriever.py`, `store.py` |
| `app/ml/` | Classifier features, inference and per-word explanations | `classifier.py`. Training lives in `ml/` |
| `app/evaluation/` | Agent and retrieval evaluation runner | `run_agent_eval.py` |
| `app/auth/` | Password hashing, sessions, `current_profile` (ADR-0005) | `deps.py` |
| `app/services.py` | Builds the retriever and classifier (cached) and the signed-in profile's transaction source and agent | n/a |

## Rules that bite here

- **Money.** Stored as integer cents (`Cents` columns named `*_cents`), handled as
  `Decimal` everywhere else, serialized as strings with two decimals (`"50.00"`). API
  inputs use the `Money`, `NonNegative` and `Positive` types in `api/schemas.py`, which quantize to
  cents. Never `float`.
- **Every query is scoped to the signed-in profile.** Routes take
  `profile: Profile = Depends(current_profile)` (`app/auth/`) and filter by `profile.id`.
  Transactions have no profile column: filter with `owned_by(profile.id)` (`db/source.py`).
  A row from another profile answers 404, as if it didn't exist. `tests/test_auth.py`
  checks each data route for 401 and a second user for 404, so add new routes there.
- **Unconfirmed categories don't count.** `to_transaction` turns a `needs_review` row
  into an uncategorized one, so a low-confidence guess never reaches budgets, alerts or
  the agent. Keep that in any new path from the DB to the engine.
- **No migrations.** `init_db` runs `create_all` at startup, which adds new tables but
  never alters existing ones. After changing a column, reset the local database
  (`docker compose down -v`, or delete `data/taxbuddy.db`) and say so in the PR.
- **Errors.** Raise `HTTPException` with a sentence a user can read (the frontend shows
  `detail` verbatim). 404 for a missing row, 409 for a conflict, 422 for invalid input,
  415 for a wrong file type. The generic handler in `main.py` logs anything else.
- **Cached services.** `services.get_*` are `lru_cache`d. Tests that change env vars
  must call `.cache_clear()`.
- **Prompts** load from `prompts/` with `load_prompt("router.v3")`. Never inline prompt
  text. **Figures** in an LLM explanation are checked by `unsupported_amounts`. If
  you add a tool, its `data` must contain every number the explanation may mention.

## Common tasks

- **New endpoint:** add it to the router for its area, with Pydantic models in
  `api/schemas.py`, a docstring (it shows in `/docs`), and a test in
  `tests/test_crud_api.py` style using the `api` fixture. Add the call to
  `frontend/src/lib/api.ts` and its type to `frontend/src/lib/types.ts`.
- **New agent tool, prompt version, tax source:** use the `add-agent-tool`,
  `new-prompt-version` and `add-tax-source` skills.
- **Run the alerts job by hand:** `cd backend && ../.venv/bin/python -m app.jobs.alerts`.
- **Evaluate the agent** (needs Ollama): `cd backend && ../.venv/bin/python -m app.evaluation.run_agent_eval --help`.

## Tests

`tests/conftest.py` points `DATABASE_URL` at a temporary SQLite file and recreates the
schema before every test (`fresh_database`, autouse). Fixtures: `db_session`, `profile`,
`api` (a `TestClient` signed in as a test user), `anonymous_api` (signed in as nobody), `retriever` (hashing embedder over a two-page corpus), `make_agent`
(with a `ScriptedLLM` that replays queued JSON). No network or model downloads in
pytest. `tests/test_pgvector.py` runs only when `TEST_POSTGRES_URL` is set (CI sets it).
