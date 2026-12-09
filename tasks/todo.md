# Task Plans

Working memory for tasks, per the workflow in `AGENTS.md`: plan here first, get the
plan confirmed, check items off while implementing, close with a review section.
Finished tasks can be pruned once their lessons/docs are captured: this file is a
workbench, not an archive.

## Current task

## Train the category model on both datasets: 2026-12-09

**Goal:** the shipped model trains on the app's data plus Emmanuel's, and every quoted
number comes from the new report. Done means: `./scripts/train` reproduces the
experiment (test macro F1 0.980, threshold 0.92), the README explains why we merged,
`./scripts/lint` and `./scripts/test` pass, and the demo import's review count is checked.

User chose: switch to the combined model after the comparison in the scratchpad
(current 0.970 / unseen 0.700, combined 0.980 / unseen 0.657, Emmanuel's unseen
merchants 0.565 → 0.649).

- [x] `ml/train.py`: read `data/processed/` with the category mapping. Train + val get
  his train + val, the app test split stays the headline. His `test_unseen` and
  `test_seen` (label-noise rows left out) are extra held-out reports
- [x] Test for the mapping in `tests/test_ml.py`
- [x] `./scripts/train`, compare with the experiment
- [x] Propagate: README (data, evaluation, why we merged, threshold, examples, limits),
  `ml/AGENTS.md`, `ai/context/domain.md`, `data/DATA_DICTIONARY.md`, `AI_USE.md`, smoke script
- [x] Lint, tests, restart the API, re-import the December CSV

**Review:** `./scripts/train` gave test macro F1 0.980, threshold 0.92, unseen merchants
0.657, Emmanuel's unseen merchants 0.649, the same as the scratch experiment.
`ml/compare_datasets.py` regenerated the comparison and every README number matches
`ml/reports/evaluation.md` and `ml/reports/dataset_comparison.md`. Lint clean, pytest
188 passed (1 skipped), Vitest 46 passed. Smoke check against the restarted app: all
16 checks pass, 3 December rows in review (Shoppers Drug Mart, PayPal Etsy, Kensington
Bakery). Still for the team: the Rogers and Bell → Phone mapping, and Emmanuel should
review the mapping as the dataset's owner.

## User accounts and a login page: 2026-12-08

**Goal:** people sign up and sign in with an email and password, and each person sees
only their own profile and data. Done means: every data endpoint answers 401 without a
session, a second user can't read, change or delete the first user's rows (404), Ask
Buddy and the alerts job use only the signed-in user's transactions, the login and
sign-up screens work in the browser, and `./scripts/lint`, `./scripts/test` and
`./scripts/build` pass.

User chose: real accounts (not a shared password), built on `nhat/analytics-ai` for Nhat
to commit. Login is UI and onboarding work that the README table gives to Divine.

**Design**
- New tables only (`users`, `auth_sessions`), so `create_all` adds them and no local
  database reset is needed. One user owns one profile. The old profile 1 keeps its
  data but has no owner: sign up and load the demo data again.
- Passwords hashed with the standard library's `hashlib.scrypt` and a random salt, so
  no new dependency. 8 to 128 characters. Emails stored lower-cased.
- Server-side sessions: a random token in an HttpOnly, SameSite=Lax cookie, only its
  SHA-256 kept in the database, 14 days. Logout deletes the row. `COOKIE_SECURE=true`
  for HTTPS hosting. The frontend calls `/api` through the Vite proxy (same origin), so
  no CORS change.
- Login failures get one message ("Email or password is incorrect") and a small
  in-memory limit: 5 failures per email in 15 minutes, then 429.
- `current_profile` dependency replaces `get_profile` and `PROFILE_ID`. Public routes:
  `/health`, `/status`, `/tax/sources`, `/ml/model`, the confusion matrix and `/auth/*`.
- `agent_logs` stays unscoped (team evaluation data, no endpoint shows questions).

**Steps**
- [x] Backend auth: models, `app/auth/` (hashing, sessions, `current_profile`),
  `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`
  → verify: `tests/test_auth.py`
- [x] Scope every query to the signed-in profile (transactions, accounts, paycheques,
  goals, budgets, alerts, imports, dashboard, analytics, demo seed and reset)
  → verify: 401 for 14 data routes, a second user gets 404 on 9 kinds of change
- [x] Per-user transaction source and agent, alerts job loops over every profile
  → verify: Ask Buddy returns CAD 50.00 for one user and 0.00 for the other
- [x] Existing tests: the `api` fixture signs in a test user, assertions unchanged
- [x] Frontend: `/login` and `/signup`, session gate, 401 returns to sign-in, Sign out in
  Settings that clears saved chats → verify: 6 new Vitest tests
- [x] Docs: README, `backend/AGENTS.md`, `frontend/AGENTS.md`, `ai/context/`, `.env.example`,
  ADR-0005, AI_USE.md → verify: no semicolons, em or en dashes
- [ ] Browser check with screenshots: not done, no browser tool in this session

**Found while building:** "Delete all data" and "Load demo profile" deleted every
user's transactions and Ask Buddy logs, and alert keys were unique across all users so
one user's alert could block another's. Both fixed and tested.

**Review**
- Needs from you: reset your local database once (`docker compose down -v`), because
  `agent_logs` gained a `profile_id` column. Team agreement on ADR-0005. Ulviyya may want
  QA steps for sign-in in `TEST_CHECKLIST.md` (her document, not edited).
- What changed: `backend/app/auth/`, `api/auth_routes.py`, `users` and `auth_sessions`
  tables, every route scoped by profile, `pages/auth/AuthPage.tsx`, the session gate in
  `App.tsx`, Sign out in Settings.
- Verified: `./scripts/test` 171 pytest passed + 1 skipped, 45 Vitest. `./scripts/lint`
  and `./scripts/build` exit 0. A live API on a throwaway SQLite database: 401 without a
  session, HttpOnly cookie, demo data for user A, user B sees nothing and gets 404 deleting
  A's row, sign-out ends the session, the sixth wrong attempt gets 429, scrypt hashes stored.
- Not verified: the screens in a real browser (no browser tool here), PostgreSQL with the
  new tables (pytest and the live run used SQLite), CI on GitHub.

## Apple-quality Track 1 & Track 2 polish: 2026-12-07

**Goal:** Fix all 6 chaos-test bugs (Track 1) and add high-impact Apple-quality polish (Track 2: clickable Overview drill-downs, optimistic review confirm + instant badge updates, and progressive streamed Ask Buddy / Tax Centre cards). Done means: every bug and new capability has automated regression tests, `./scripts/lint`, `./scripts/test`, and `./scripts/build` pass, and live browser QA confirms every flow on desktop and `390x844` mobile.

**Plan**
- [x] **Backend Track 1 (`spending.py`, `tools.py`, `agent.py`, `transaction_routes.py`, `alerts.py`, `profile_routes.py`, `status_routes.py`):**
  - Resolve everyday category aliases (e.g. `"food"` → `Groceries` + `Dining`, `"rent"` → `Housing`, `"coffee"` → `Dining`) and explain available categories instead of returning `CAD 0.00` for unknown categories.
  - Prune obsolete unread alerts in `generate_alerts` and reconcile alerts after `DELETE /accounts/{id}`, `DELETE /transactions/{id}`, `PATCH /transactions/{id}`, and `PUT /budgets`.
  - Escape `%`, `_`, `\\` in `/transactions` `ilike` search.
  - Include `vision` capability status (`enabled`, `model`) in `GET /status` so UI can gate receipt scanning cleanly.
- [x] **Backend Track 2 (`agent.py`, `ai_routes.py`):** add `Agent.ask_stream()` and `POST /agent/ask/stream` SSE endpoint yielding `status`, `routed`, `tool_result`, and `done` events (and logging to `agent_logs`), keeping `POST /agent/ask` 100% compatible.
- [x] **Frontend Track 1 (`api.ts`, `index.css`, `AccountsPage.tsx`, `SavingsPage.tsx`, `ReceiptSheet.tsx`, `Settings.tsx`, `Dashboard.tsx`):**
  - Humanize Pydantic list validation errors (no raw `"0 monthly limit"`).
  - Clear stale server errors on input change in Account & Goal forms. Guard double-click on `Save budgets`. Refresh sidebar badges on account/budget changes.
  - Gate `ReceiptSheet` cleanly on 0 usable accounts and when vision is off. Strip whitespace/`$` from paid amount. Remove `.env` jargon from main modal subtitle and show Receipt scanning setup row in Settings.
  - Fix Settings model card copy (dynamic competing models) and mobile table width. Add `whitespace-nowrap` on `.tabular`/`.hero-figure` and `overflow-wrap: anywhere` on `.large-title`. Replace backend Alerts subtitle copy on Overview.
- [x] **Frontend Track 2 (`CategoryBars.tsx`, `Dashboard.tsx`, `TransactionsPage.tsx`, `shell.tsx`, `AskBuddyPage.tsx`, `AnswerCard.tsx`, `TaxCentrePage.tsx`):**
  - Sync URL filters (`category`, `account`, `q`, `start`, `end`, `review`) in `TransactionsPage` with removable date-range pill and `Clear filters`.
  - Make Overview category bars, accounts, budgets, alerts, and recurring payments click through to matching filtered views.
  - Optimistic review confirm in `TransactionsPage` with instant sidebar badge adjustment (`adjustBadge` in `shell.tsx`) and rollback on error.
  - Progressive live `AnswerCard` via `api.askStream` showing routed tool and instant Python figures / CRA sources while the LLM writes its explanation.
- [x] **Verification:** add pytest + Vitest coverage. Run `./scripts/format`, `./scripts/lint`, `./scripts/test`, `./scripts/build`. Run live browser verification on desktop & `390x844` mobile and restore Alex's clean demo profile.

**Review (2026-12-07)**
- **What changed:** Completed all Track 1 chaos-QA fixes and Track 2 Apple-quality upgrades across backend (`spending.py`, `tools.py`, `agent.py`, `ai_routes.py`, `alerts.py`, `profile_routes.py`, `transaction_routes.py`, `status_routes.py`) and frontend (`types.ts`, `api.ts`, `shell.tsx`, `index.css`, `ui.tsx`, `CategoryBars.tsx`, `Dashboard.tsx`, `TransactionsPage.tsx`, `ReceiptSheet.tsx`, `AccountsPage.tsx`, `SavingsPage.tsx`, `Settings.tsx`, `AskBuddyPage.tsx`, `AnswerCard.tsx`, `TaxCentrePage.tsx`), with 8 new pytest tests and 5 new Vitest tests.
- **How it was verified:**
  - `./scripts/lint`: `All checks passed!`, `73 files already formatted`, `tsc --noEmit` exit 0.
  - `./scripts/test`: pytest `141 passed, 1 skipped in 6.41s`. Vitest `7 passed (7)` / `39 passed (39)`.
  - `./scripts/build`: `vite build` succeeded in `187ms`.
  - Live browser QA at `http://localhost:5173` (desktop `1440x900` + mobile `390x844`, Light mode): all 17 live checks passed (Overview drill-downs, `%%%%` search = `0`, ReceiptSheet gating, optimistic review confirm, humanized budget validation, account error clearing, Settings SVM copy + Receipt scanning row, Ask Buddy `"foood"` → `CAD 532.42` via `/agent/ask/stream`, `"dragons"` → clickable category chips, Tax Centre streaming + CRA citations, 0-account alert reconciliation → `"All clear"`, `390x844` 0 horizontal scroll, and clean Alex demo restore).
- **Unconfirmed:** `tests/test_pgvector.py` skipped locally (`TEST_POSTGRES_URL` unset). Receipt image OCR live path remains off locally while `VISION_MODEL` is unset in `.env`.

---

## Easier to use for everyone (cognitive accessibility and plain language): 2026-12-07

**Goal:** a first-time user with low digital or financial literacy, or a cognitive
disability, can finish the main workflow (load data → check the review queue → read the
month → ask a question) without help. Keep everything the course grades visible (tool,
reason, sources, confidence). **Owner:** UI/UX is Divine's area in the README team table,
so Divine reviews and merges. **Deadline risk:** D2L 2026-12-09, demo 2026-12-10, so
phase 1 only now. Phase 2 goes to "Known limits and next steps".

**Audit (2026-12-07, evidence):**
- `--ink-3` `#8e8e93` (43 uses) is 3.26:1 on white and 2.99:1 on `#f5f5f7`. WCAG AA
  needs 4.5:1. Fails.
- 84 text sizes at 13 px or below (38 at 10 to 12 px), many in explanations people need.
- Jargon with no explanation: Net worth, Deficit/Surplus, GIC, "confidence 20%",
  "match 0.63", step tags LLM/PYTHON/TOOL/RULE, "Prompt router.v3".
- Review queue: the main button is "Confirm Transport" even when the model is only 20%
  sure, which invites confirming a wrong guess.
- Already good: labelled nav with icons, one page per job, native `<dialog>`, "Delete all
  data" asks first, empty and error states.

**Phase 1 (now):**
- [x] Contrast: darken light-mode `--ink-3` to ≥ 4.5:1 on `bg` and `surface` → verify: contrast script
- [x] Readable text: raise body and explanation text below 13 px to at least 13 px. Keep 11 to 12 px only for chips/tags → verify: grep count, screenshots
- [x] Plain words beside the terms: one-line explanations for Net worth, Deficit/Surplus, GIC. The deficit as a sentence ("You spent CAD X more than you earned") → verify: Vitest
- [x] Review queue asks a question: "Is this Transport?" → **Yes** / **No, choose another**, with confidence in words ("not sure: 20%") → verify: Vitest, QA review IDs
- [x] Answer card in plain words: tags LLM → "AI", PYTHON/TOOL → "Calculated"/"Searched", RULE → "Fixed text". "match 0.63" → "closeness 0.63". Prompt version under "Technical details" → verify: `AnswerCard.test.tsx`
- [x] Targets ≥ 40 px for chips and small buttons → verify: screenshots
- [x] `./scripts/lint`, `./scripts/test`, `./scripts/build`. Screenshots light/dark and 390 px. Re-record the demo video

**Phase 2 (after the demo, next steps):** a "What to do next" card on Overview. Undo on
category changes and mark-as-read. A larger-text setting (needs px → rem). A short
first-visit tour. Usability test with 3 people outside the team.

**Review (2026-12-07):**
- Changed: `index.css` (`--ink-2` `#5c5c61`, `--ink-3` `#707075` light, `#98989d` dark:
  4.5:1 or more on `bg`, `surface`, `surface-2`). No text under 12 px, explanations at 13 px.
  `Dashboard.tsx` (net worth explained, `surplusSentence`, simpler review banner).
  `AccountsPage.tsx` (GIC in plain words). `TransactionsPage.tsx` and `TransactionSheet.tsx`
  (yes/no question, "N% sure", both answers equal weight, removed the claim that corrections
  already retrain the model). `AnswerCard.tsx` (tags "AI model", "Calculator", "Search",
  "Fixed text", "closeness", prompt version as "Technical detail"). `ui.tsx` buttons 40 px,
  segmented control 36 px inside a 40 px track.
- Verified: `./scripts/lint` 0, `./scripts/build` 0, `./scripts/test` 99 pytest passed +
  1 skipped, 30 Vitest passed (new `Dashboard.test.ts`, sheet and answer-card tests updated to
  the new copy and extended). Screenshots in light, dark and 390 px: no horizontal scroll.
  Demo video re-recorded.
- Not verified: no screen-reader pass and no usability test with real users. `surface-3`
  backgrounds still give `ink-3` about 4.0:1 (used rarely).
- Manual QA to re-run (wording changed): QA-06, QA-12, QA-13, QA-15, QA-16.

## High-impact bug fixes before submission: 2026-12-06

**Goal:** Fix the high-impact frontend, backend/finance, and AI/RAG/ML bugs surfaced by the codebase audit before the 2026-12-09 D2L submission, adding a regression test for every bug and zero new dependencies. Done means: every bug below has a regression test that catches it, all fixes are implemented cleanly, and `./scripts/lint`, `./scripts/test`, and `./scripts/build` pass.

**Affected files**
- Backend finance & alerts: `backend/app/finance/transfers.py`, `backend/app/finance/savings.py`, `backend/app/jobs/alerts.py`
- Backend API, DB & import: `backend/app/api/profile_routes.py`, `backend/app/api/schemas.py`, `backend/app/api/transaction_routes.py`, `backend/app/api/ai_routes.py`, `backend/app/api/status_routes.py`, `backend/app/imports/csv_import.py`
- Agent, RAG & ML: `backend/app/agent/agent.py`, `backend/app/agent/tools.py`, `backend/app/rag/retriever.py`, `backend/app/rag/ingest.py`, `backend/app/rag/documents.py`, `backend/app/rag/store.py`, `backend/app/evaluation/run_agent_eval.py`, `backend/app/ml/features.py`, `ml/train.py`, `ml/generate_data.py` *(optional retrain, see Open Questions)*, `prompts/router.v4.md` *(optional, see Open Questions)*
- Frontend: `frontend/src/App.tsx`, `frontend/src/index.css`, `frontend/src/components/ui.tsx`, `frontend/src/components/Sheet.tsx`, `frontend/src/components/charts/TrendChart.tsx`, `frontend/src/pages/Dashboard.tsx`, `frontend/src/pages/Settings.tsx`, `frontend/src/pages/ask/AskBuddyPage.tsx`, `frontend/src/pages/ask/AnswerCard.tsx`, `frontend/src/pages/paycheques/PaychequesPage.tsx`, `frontend/src/pages/savings/SavingsPage.tsx`, `frontend/src/pages/transactions/TransactionsPage.tsx`, `frontend/src/pages/transactions/TransactionSheet.tsx`
- Tests: `tests/test_finance.py`, `tests/test_crud_api.py`, `tests/test_imports.py`, `tests/test_alerts.py`, `tests/test_agent.py`, `tests/test_rag_and_api.py`, `tests/test_ml.py`, `frontend/src/pages/transactions/TransactionSheet.test.tsx`, `frontend/src/pages/ask/AnswerCard.test.tsx` (plus focused page/helper tests)

**Plan**

- [x] **Finance engine (`transfers.py`, `savings.py`):** allow `Transfer`-labelled transactions to still pair with an unlabelled opposite leg in another account so one-sided labels never inflate income/spending. Add `"education"`, `"health"`, `"groceries"`, `"transport"` to `ESSENTIAL_CATEGORIES` (kept `"phone"` reviewable to preserve the CAD 85.09 eval baseline) → verify: `./scripts/test tests/test_finance.py tests/test_eval_dataset.py` (16 passed)
- [x] **API validation, filters & Postgres safety (`api/*`, `csv_import.py`):** reject explicit `null` for non-nullable fields on `PATCH /accounts/{id}` and `PATCH /goals/{id}`. Bound `paycheque_summary` `year` (`1900 to 2100`). Validate `BudgetIn.category` and CSV `Category` values against `CATEGORIES`. Align `GET /transactions` `Uncategorized` and category filters with `needs_review`. Truncate `AgentLog.tool` to 40 chars before insert. Tighten `_llm_reachable` (require `2xx`, pass Bearer token if configured, check `LLM_MODEL` availability on Ollama) → verify: `./scripts/test tests/test_crud_api.py tests/test_imports.py tests/test_rag_and_api.py`
- [x] **Alerts job (`alerts.py`):** replace frozen `"in N days"` GIC title with maturity date, normalize `payment.merchant` in subscription `dedupe_key`, and handle concurrent `IntegrityError` on `dedupe_key` via savepoints → verify: `./scripts/test tests/test_alerts.py` (6 passed)
- [x] **Agent guardrails & tool schemas (`agent.py`, `tools.py`):** expand `_MONEY` for trailing/word amounts (`"500 dollars"`, `"500 CAD"`), exclude count keys from allowed amounts, and guard `Decimal.InvalidOperation`. Reject `bool` in `_cited_sources`. Fail closed on tax `LLMError`. Catch `tool.run()` exceptions inside `Agent.ask()`. Normalize placeholder dates (`"null"`, `""`) and forbid unexpected extra keys in `PeriodArgs` → verify: `./scripts/test tests/test_agent.py` (24 passed)
- [x] **RAG retrieval & store correctness (`retriever.py`, `documents.py`, `ingest.py`, `store.py`, `run_agent_eval.py`):** apply `min_score` threshold before `top_k` truncation and ignore bare calendar years in `codes_in`. Preserve heading hierarchy (`h2 > h3`) in `ingest.py` and keep `retrieved_on` on load. Update all columns on `PgVectorStore` `ON CONFLICT`, upsert in `InMemoryVectorStore`, and guard zero-vector searches. Check `expected_docs` during calibration and log `explanation_source` in `run_agent_eval.py` → verify: `./scripts/test tests/test_rag_and_api.py` (17 passed)
- [x] **ML bugs (`train.py`, `features.py`):** fix `choose_threshold` `np.nan or 0` JSON fallback, seed `LinearSVC`, fix `KeywordBaseline` rule ordering and dead `"visa payment"` rule, fix `explain()` `char_wb` boundary attribution + binary `coef_` handling (left `prepare_text` / `ml/artifacts/` untouched to keep train/serve parity until retrain is requested) → verify: `./scripts/test tests/test_ml.py` (9 passed)
- [x] **Frontend state, math, pagination & AI card bugs (`TransactionSheet.tsx`, `TransactionsPage.tsx`, `SavingsPage.tsx`, `PaychequesPage.tsx`, `Settings.tsx`, `AskBuddyPage.tsx`, `TaxCentrePage.tsx`, `AnswerCard.tsx`, `App.tsx`):** reset `busy` in `finally`/`useEffect` and guard stale `api.predict` calls + error state in `TransactionSheet`. Fix case-insensitive `"no transactions"` empty state in `SavingsPage`. Replace float net-pay math with integer cents in `PaychequesPage`. Clear `sessionStorage` chat threads on demo seed/reset in `Settings`. Guard `Enter` while `busy` in `AskBuddyPage`. Switch `TransactionsPage` "Show more" to `offset` pagination and handle `null` category display. Add URL protocol/parse helper + Error Boundaries in `App.tsx` and fix `AnswerCard` copy for `none` tool, tax `template` fallback, and dynamic source count → verify: Vitest suite passes
- [x] **Frontend Tailwind v4 conflicts, modal/chart lifecycle & dashboard polish (`ui.tsx`, `Sheet.tsx`, `TrendChart.tsx`, `Dashboard.tsx`, `index.css`):** replace conflicting utility overrides with `Card` `flush`, `Select` `compact`, and conditional margin in `AskBuddyPage`. Move `.enter` to `@utility enter`. Use `useId()` and stop double `onClose` in `Sheet`. Re-attach `ResizeObserver` when toggling `TrendChart` views. Remove `<Button>` nested inside `<Link>` on `Dashboard`. Handle alert dismissal errors + truncation cleanly → verify: `./scripts/build` (`open\:enter` present in compiled CSS) + `./scripts/lint` + Vitest pass
- [x] **Pre-merge verification:** run `ai/checklists/pre-merge.md` → verify: `./scripts/format`, `./scripts/lint`, `./scripts/test`, and `./scripts/build` all exit 0

**Review**

- Needs from you: confirm if you also want a follow-up pass to (1) strip cities + add `"Personal"` in `ml/` and re-run `./scripts/train`, (2) add `prompts/router.v4.md` without the verbatim F1 few-shot example and re-run the Ollama eval, or (3) exclude `Phone` from `suggest_savings` and update F9 (`CAD 85.09`).
- What changed: fixed all code-level bugs across finance (`transfers.py`, `savings.py`), API/DB/import (`schemas.py`, `profile_routes.py`, `transaction_routes.py`, `ai_routes.py`, `status_routes.py`, `csv_import.py`), alerts (`alerts.py`), agent (`agent.py`, `tools.py`), RAG (`retriever.py`, `ingest.py`, `documents.py`, `store.py`, `run_agent_eval.py`), ML (`train.py`, `features.py`), and frontend (`App.tsx`, `index.css`, `ui.tsx`, `Sheet.tsx`, `TrendChart.tsx`, `Dashboard.tsx`, `Settings.tsx`, `AskBuddyPage.tsx`, `TaxCentrePage.tsx`, `AnswerCard.tsx`, `PaychequesPage.tsx`, `SavingsPage.tsx`, `TransactionsPage.tsx`, `TransactionSheet.tsx`), with 20 new pytest tests and 11 new Vitest tests (`frontend/src/pages/regressions.test.tsx`, `TransactionSheet.test.tsx`, `AnswerCard.test.tsx`).
- How it was verified: `./scripts/format` (0 changes), `./scripts/lint` (`All checks passed!`, `65 files already formatted`, `tsc --noEmit` clean), `./scripts/test` (`99 passed, 1 skipped in 2.16s` pytest + `27 passed` Vitest across 5 test files), `./scripts/build` (`built in 239ms`, verified `open\:enter` emitted in `frontend/dist/assets/*.css`).
- Unconfirmed: `tests/test_pgvector.py` was skipped locally (no `TEST_POSTGRES_URL` set). Live Ollama / browser walkthrough not re-run in this pass. `ml/artifacts/` and `data/tax_docs/` were not regenerated.
- Follow-ups / deferred: optional ML retrain (`prepare_text` city stripping + `"Personal"` category), `prompts/router.v4.md` + fresh held-out eval set, and re-ingesting `data/tax_docs/` with the new heading hierarchy (`python -m app.rag.ingest`).

---

## Whole proposal, one branch per member. Repo-specific agent files: 2026-12-06

**Goal:** Every feature in `DevAgents_proposal.pdf` runs locally from the README, with a
polished UI, and each member's part sits in its own folders so it can go on that member's
branch for them to review and own. Done means: `./scripts/setup`, `./scripts/dev`,
`./scripts/test`, `./scripts/lint` and `./scripts/build` pass. The main workflow (onboard →
import CSV → review categories → dashboard → Ask Buddy → Tax Centre) works in a browser
against PostgreSQL and the local LLM. Agent instruction files describe the real code.

**Branch map: superseded, do not use:** drawn from the proposal. The README's updated team table assigns roles differently (Ulviyya is QA). Re-map once the user confirms owners for the unassigned areas.

| Branch | Owner | Paths |
| --- | --- | --- |
| `nhat/analytics-ai` | Nhat | agent layer, `backend/app/{finance,agent,rag,llm,evaluation}`, `prompts/`, `evaluation/`, `data/tax_*` |
| `ulviyya/database-api` | Ulviyya | `backend/app/{db,api/*crud*,imports,jobs}`, `docker-compose.yml`, `data/demo/` |
| `emmanuel/ml-classifier` | Emmanuel | `ml/`, `backend/app/ml/`, `/ml` routes |
| `divine/frontend-shell` | Divine | `frontend/` scaffold, design system, shell, onboarding, dashboard, settings. CI. Scripts |
| `motunrayo/frontend-screens` | Motunrayo | `frontend/src/pages/{transactions,accounts,paycheques,savings,ask,tax}` |

**Plan**

- [x] DB layer: SQLAlchemy models (profiles, accounts, transactions, import batches,
      paycheques, goals, budgets, alerts, document chunks, agent logs). Postgres via
      Docker, SQLite for tests → verify: tests on SQLite, live run on Postgres
- [x] CRUD + CSV import (bank layouts, cleaning, duplicates, per-row errors) + demo seed
- [x] Scheduled alerts job (budget, subscription, GIC maturity) + CLI
- [x] Agent reads transactions from the DB. Agent logs. Pgvector store run for real
- [x] ML: synthetic labelled data, EDA, group split, rule baseline vs NB/LogReg/SVM,
      threshold on validation, test once, confusion matrix, explanations, MLflow
- [x] ML in the API: categorize on import, flag uncertain, user corrections
- [x] Frontend: design system + 9 screens, charts, loading/empty/error states, tests
- [x] Scripts (setup/dev/build/train) + CI enabled
- [x] Repo-specific agent files: nested AGENTS.md per area, TaxBuddy skills, context docs
- [x] README, diagram, AI_USE.md, requirements status. Verify end to end in a browser

**Review**

- Needs from you: Git identity and how the drafts reach each member's branch (nothing
  is committed). Team agreement on ADR-0002 and ADR-0003. Refresh your own `.env`
  from `.env.example` (its old `DATABASE_URL` points at port 5432).
- What changed: DB, CRUD API, CSV import, alerts job (`backend/app/{db,api,imports,jobs}`).
  ML pipeline (`ml/`, `backend/app/ml/`). React app (`frontend/`, 9 screens). Scripts
  wired for both stacks plus `scripts/train`. CI enabled. `backend|frontend|ml/AGENTS.md`
  (+ CLAUDE.md/GEMINI.md adapters). 5 TaxBuddy skills. Architecture, glossary,
  requirements, testing convention. README sections. ADR-0003. AI_USE.md.
- How it was verified: `./scripts/test` (79 pytest + 1 skipped, 16 Vitest),
  `./scripts/lint`, `./scripts/build`, `./scripts/setup` twice, `./scripts/train`
  (report identical apart from its timestamp), `./scripts/dev` against Docker
  PostgreSQL, `demo-check/smoke.sh` all green with `qwen2.5:3b`, pgvector test against
  live PostgreSQL, browser walk-through of 13 views with no console errors and no
  horizontal overflow at 390px.
- Unconfirmed: CI hasn't run on GitHub. The Mermaid diagram wasn't rendered. The
  `./scripts/dev` SQLite fallback (Docker stopped) wasn't exercised. Fresh-laptop setup.

---

## Nhat's proposal tasks: analytics, agent, RAG, evaluation: 2026-12-06

**Goal:** Build the proposal's "Nhat: Advanced analytics & AI" work on branch
`nhat/analytics-ai`. Done means: the calculation engine (spending, transfers, recurring
payments, savings) and an agent with ≥2 tools, versioned prompts, RAG over official
sources with a no-match rule, and an evaluation of 15 to 20 questions all run locally.
`./scripts/test` and `./scripts/lint` pass. The results are in the README.

**Plan**

- [x] `backend/app/finance/`: engine with signed Decimal money → verify: QA sample = 50.00 / 60.00
- [x] `backend/app/rag/`: ingest 10 official pages, heading-based chunks, embeddings, retriever
- [x] `backend/app/agent/` + `llm/`: route → tool → explain → guard. 4 tools. Router v1 to v3
- [x] API: `POST /agent/ask`, `/analytics/*`, `/health` → verify: live server with curl
- [x] Evaluation: 20-question set, hand-computed answers, separate calibration set
- [x] Run the evaluation on the real model. Fix the two worst failures. Re-run
- [x] Docs: README sections, prompts/README, architecture, glossary, ADR-0002, AI_USE.md

**Review**

- Needs from you: commit and open the PR (nothing committed yet). Team agreement on
  ADR-0002 (local Ollama LLM). Divine to enable CI (tests need no PyTorch, but
  `scripts/setup` installs it: use the CPU wheel index in CI).
- What changed: engine, agent, RAG, API routes and evaluation in `backend/app/`. 46
  tests in `tests/`. `scripts/` wired for Python (`build` still a stub). Docs above.
- How it was verified: `./scripts/test` 46 passed. `./scripts/lint` clean. `./scripts/setup`
  ran twice. Live server returned /health, analytics and agent answers over HTTP.
  Agent evaluation on `qwen2.5:3b`: router v3 18/20 → 20/20 after fixes (fixes found on
  the same set, so this overstates new-question accuracy).
- Unconfirmed: `PgVectorStore` has never run against PostgreSQL. CI has not run.
- Follow-ups / deferred: connect `TransactionSource` and the tax index to the database.
  `finance_answer.v2` that lists what makes up a savings total. A fresh question set.

---

## Encode the course requirements: 2026-12-06

**Goal:** Every graded requirement from the course brief has a home that agents load
and a check that proves it. Done means: `ai/context/requirements.md` covers components,
engineering rules, must-haves, repo contents, README sections, presentation and
rubric. `ai/checklists/submission.md` checks each one. `prompts/` and `AI_USE.md` exist.
The README has every required section. Links resolve.

**Plan**

- [x] `ai/context/requirements.md` with TaxBuddy's choice and status per component
- [x] `ai/checklists/submission.md` replaces `release.md`, grouped by rubric criterion
- [x] `AGENTS.md` snapshot and loading policy. Conventions for prompts, tests, ML/agent
      evaluation, authorship, secrets in history
- [x] Architecture: required repo layout, user-approval points, explainability invariants
- [x] `prompts/README.md` + `.claude/rules/prompts.md`. `AI_USE.md`. `.env.example` fake values
- [x] README: the eleven required sections, with results marked pending
- [x] Verify: link check, JSON parse, hooks still no-ops

**Review**

- Needs from you: confirm the `AI_USE.md` attribution and the prompt naming
  (`<name>.v<N>.md`). The team may prefer one file per prompt edited across commits.
- What changed: see the files above.
- How it was verified: link check over every Markdown file. `jq` on JSON. Hooks run.
- Follow-ups / deferred: none until code lands. Then update the Status column in
  `ai/context/requirements.md` and fill the README's pending sections.

---

## Adopt the AI-native project template: 2026-12-06

**Goal:** Add the agent layer from
[ClaudeCodeTemplate](https://github.com/Practicinginhell/ClaudeCodeTemplate) to TaxBuddy
without disturbing the team's README or documentation. Done means: `AGENTS.md`,
`ai/context/` and the checklists describe TaxBuddy (from the proposal and README).
Every path the template names exists. JSON config parses. Hooks stay no-ops while
`scripts/` are stubs.

**Plan**

- [x] Copy the generic layer (`.claude/`, `ai/`, adapters, `scripts/`, `.github/`,
      root config). Keep the project README, skip `src/`, `tests/`, `docs/`,
      `example-skill`, and the template's bug-report template
- [x] ADRs live in `TaxBuddy-Documentation/adr/`. Repoint all `docs/adr` references
- [x] Fill the Project Snapshot, architecture, glossary and conventions from the
      proposal and README
- [x] Adapt checklists (synthetic data, QA IDs, LLM/RAG security, demo & submission)
      and the PR template
- [x] README section on working with AI agents
- [x] Verify: JSON parses, hooks exit 0 on stubs, no stale path references

**Review**

- Needs from you: none to keep this change. Wiring `scripts/` waits for the first code.
- What changed: see the commit or PR that adds this entry.
- How it was verified: `jq` on JSON files. Each hook run with sample input. Grep for
  `docs/`, `src/`, `example-skill` finds only illustrative examples.
- Follow-ups / deferred: when frontend/backend code lands, run the `wire-stack`
  skill, replace "TBD" paths in `ai/context/architecture.md` and the glossary's
  "In code" column, and narrow `paths:` in `.claude/rules/`.

---

_Start the next non-trivial task by writing its plan below, using this shape:_

---

## <Task name>: <YYYY-MM-DD>

**Goal:** <one sentence: what "done" observably means>

**Plan**

- [ ] <Step> → verify: <command or observable check>
- [ ] <Step> → verify: <…>
- [ ] Run `ai/checklists/pre-merge.md` → verify: all items pass

**Review** *(fill in when done)*

- Needs from you: (decisions/approvals blocking progress, "none" if none)
- What changed:
- How it was verified:
- Follow-ups / deferred:

## Formula audit fixes: 2026-12-07

Audit of every calculation (finance engine, net worth, paycheque, alerts, tax pages). Owner of
the finance engine is not in the README team table. The team decides authorship later.
Done means: each bug has a test that failed before the fix, `./scripts/test` and
`./scripts/lint` pass, and the agent evaluation still scores 20/20 with `tax_answer.v2`.

- [x] Refunds: a positive amount in a spending category lowers that category's spending
      instead of counting as income (`finance/spending.py`, `summarize` + `monthly_totals`)
- [x] Savings averages: a partial month counts by its share of days (`months_spanned`)
- [x] Net worth computed once in Python (`finance.net_worth`), served by `GET /accounts/net-worth`.
      Accounts page stops adding floats in the browser
- [x] A credit card's amount owed can't be negative (create and edit)
- [x] `prompts/tax_answer.v2.md`: name the tax year a figure applies to. Re-run the evaluation

### Review

- Tests first: three new tests failed before the fixes (refund, partial month, net worth +
  negative credit owed), then passed. `./scripts/test`: 104 passed, 1 skipped. Vitest 30.
  `./scripts/lint` and `./scripts/build` exit 0.
- Agent evaluation, `router.v3` + `tax_answer.v2`, `qwen2.5:3b`: 20/20 answers, 20/20 tools.
  T4 now says "For 2025". The v1 run is kept in `evaluation/results/run3-tax_answer.v1/`.
- Running app: `/accounts/net-worth` and the dashboard both give CAD 10,740.55.
- Not changed: the classifier still labels words like "refund" as Income, so most refunds
  stay income unless the user files them under a spending category.

## Receipt scanning with Muse Ember: 2026-12-07

User chose: scan a receipt photo into a transaction (not images in Ask Buddy). Evaluate on both
Muse Ember and qwen2.5:3b. Keep Muse Ember spend under USD 2.00.
Done means: a receipt photo becomes a draft (date, merchant, total, suggested category) that the
user edits and confirms before it is saved. Works only when a vision model is configured and says
so otherwise. Tests cover the client, the reader and the endpoints. The agent evaluation has a
Muse Ember run next to the qwen run, plus a receipt evaluation, with the cost under USD 2.00.

- [x] `llm/client.py`: optional images on `complete_json` (data-URL parts), token usage totals.
      `vision_client_from_env()` from `VISION_*`, falling back to `LLM_*`. Off when `VISION_MODEL` unset
- [x] `prompts/receipt_extract.v1.md`: read printed date, merchant, total. Never compute. Null if unreadable
- [x] `imports/receipt.py`: `read_receipt` validates the model's reply (Decimal total > 0, real date not
      in the future, merchant) → draft. Classifier suggests the category
- [x] API: `POST /transactions/receipt` (jpeg/png/webp, 5 MB, 415/422/503) and `POST /transactions`
      (save one confirmed transaction, duplicate-checked by fingerprint)
- [x] Frontend: "Scan receipt" sheet on Transactions → editable draft → confirm. Vitest test
- [x] Tests first for each backend piece → `./scripts/test`, `./scripts/lint`, `./scripts/build`
- [ ] Evaluation: synthetic receipt images + expected values. `run_receipt_eval`. Agent eval report per
      model. `--max-cost` (default 2.00) stops a paid run. Record cost
- [x] Docs: README (feature + photos go to Meta's API, synthetic receipts only), `.env.example`,
      architecture, prompts/README, AI_USE

### Review

- Needs from you: a Meta API key in `.env` (none there now), then the two Muse Ember runs below.
- What changed: image parts + token totals in `llm/client.py`. `vision_client_from_env`.
  `imports/receipt.py`. `POST /transactions/receipt` (draft only) and `POST /transactions`.
  `ReceiptSheet` on Transactions. `prompts/receipt_extract.v1.md`. 8 synthetic receipts
  (`make_receipts.py`), `run_receipt_eval.py`, `cost.py` (`--max-cost`, default USD 2.00) in both runners.
- Verified: `./scripts/test` 129 passed + 1 skipped, Vitest 34. `./scripts/lint` and `./scripts/build`
  exit 0. Live app: the receipt endpoint answers 503 "set VISION_MODEL" with scanning off.
  qwen2.5:3b: agent 20/20 answers, 20/20 tools. Receipts: Ollama rejects images (HTTP 400).
- Not yet run: Muse Ember agent evaluation and receipt evaluation (no key). The scan sheet hasn't
  been tried in a browser against a real vision model.

## Classifier: Personal category, made stronger: 2026-12-07

User asked to add Personal to the generator and retrain, then (after the first retrain was weaker)
to "make it stronger". Done means: Personal is learned, the review queue works again, decisions use
no test rows, tests pass, every quoted number comes from `ml/reports/evaluation.md`.

- [x] Personal merchants in `ml/generate_data.py` (gyms stay Health). Baseline keywords
- [x] Bug: `ml/train.py` kept its own category list and dropped all 97 Personal rows → imports `app.categories`
- [x] Bug: crash when no test row is below the threshold → that example is left out
- [x] Keyword-hint features (`KeywordHints` in `backend/app/ml/features.py`), credited to words in explanations
- [x] Threshold chosen on unseen merchants (5-fold GroupKFold by merchant over train + validation)
- [x] README, domain, architecture, ml/AGENTS.md, Settings text, AI_USE updated from the new report

### Review

- First retrain (+ Personal only): test macro F1 0.843, threshold 0.21, 0% of errors sent to review,
  6 tests failed. Final: validation 0.985, test 0.990 (baseline 0.818), unseen merchants 0.758
  (baseline 0.765), threshold 0.81, 100% of test errors sent to review. Demo statement: 2 rows to review.
- Verified: `./scripts/test` 129 passed + 1 skipped, Vitest 34. Lint and build exit 0. Live
  `GET /ml/model` reports linear_svm, 0.81, 15 classes.
- Caveat (in README): the test split was scored after the first retrain and again after the changes.

## Classifier: strongest version: 2026-12-07

User: "make it strongest", by generating training data. Then chose amount + embeddings (ADR-0004).

- [x] Generator: 10 to 14 more merchants per category (16 to 36 each), 6,000 rows. None added to KEYWORDS
- [x] Amount-size token in `prepare_text`. `NameMeaning` embedding (shared `load_sentence_model`)
- [x] NB stays in the comparison on text features only (can't take negative values)
- [x] Fixed my own bugs, caught on dev data: baseline's `endswith(moneyin)` check. Split key now
      leaves the amount band out (it had leaked rows: validation F1 1.000)
- [x] Load failure of the embedding model → no classifier → rows go to review (tested)
- [x] ADR-0004, CI cache for the model, testing-convention exception, README/docs/AI_USE

### Review

- Dev (train + validation folds holding out merchants), same new data: unseen-merchant F1
  0.667 (TF-IDF + hints) → 0.728 (+ amount) → 0.811 (+ embeddings).
- Final, test used once: test macro F1 0.970 (baseline 0.562). Unseen-merchant stress 0.700
  (baseline 0.530). Threshold 0.91. 86.4% of wrong test predictions sent to review. Demo statement
  sends 3 rows to review.
- Verified: 133 pytest + 1 skipped, Vitest 34, lint and build exit 0. Live `/ml/predict` works.
- Not verified: CI with the model cache (never run on GitHub). Import speed on a very large CSV
  (each row is predicted separately, names are embedded once and cached).
