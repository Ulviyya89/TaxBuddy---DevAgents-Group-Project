# Convention: Testing

> Load when writing tests or verifying a change. The test suite is the agent's main
> feedback loop: these rules keep that loop trustworthy.

## Principles

- **A change isn't done until `./scripts/test` proves it.** "It should work" is not
  evidence.
- **Bug fixes start with a failing test** that reproduces the bug, then make it pass.
- **Never weaken a test to make it pass.** If a test is genuinely wrong, explain why
  before changing it (see `.claude/agents/test-runner.md`, the same rule for humans).
- **Test behavior, not implementation.** Tests should survive a refactor that
  preserves behavior.
- **Deterministic or deleted.** Flaky tests get fixed or removed, never retried into
  submission.

## What to test where

| Layer | What it covers | Speed budget |
| --- | --- | --- |
| Unit | Pure logic, edge cases, error paths | milliseconds |
| Integration | Component boundaries (DB, API contracts) | seconds |
| End-to-end | Critical user journeys only | minutes, few of them |

## Project specifics

- **Automated:** pytest in `tests/`, run in GitHub Actions through `./scripts/test`.
  The course requires at least eight passing tests in CI. First targets:
  calculation functions, CSV ingestion (missing columns, duplicates, cents), API
  validation errors, `/health`, and the agent's no-match rule with a stubbed LLM.
- **Manual QA:** user-facing behaviour is verified with
  [TEST_CHECKLIST.md](../../../TaxBuddy-Documentation/qa/TEST_CHECKLIST.md) (QA-01 to
  QA-16). A change to a covered screen names the affected QA IDs in its PR.
- **Shared fixture:** the three sample purchases in the QA checklist (groceries
  CAD 50.00, transport CAD 10.00, total CAD 60.00). Reuse them in automated tests so
  both kinds of test agree.
- **ML evaluation:** split before any fitting (TF-IDF included) so nothing leaks.
  Choose the model and threshold on validation data and touch the test split once.
  Report the baseline, train vs test scores, the metric and threshold with their
  justification, and a confusion matrix with the classes it confuses. Log runs to
  MLflow.
- **AI evaluation:** a 15 to 20 question set with expected answers and expected tools,
  including no-match questions (e.g. QA-15's fictional "Maple Moon County"). Report
  correct answers, tool-selection accuracy, and the two worst failures with their
  fixes. Re-run it for each prompt version and record the scores in
  `prompts/README.md`.
- **Layout:** tests live in `tests/`. `pytest.ini` puts `backend/` on the import path, so
  tests import `app.…`. Run one file or test with `./scripts/test tests/test_finance.py -k transfer`.
- **No network, no model in unit tests:** `tests/conftest.py` provides a `ScriptedLLM`
  (queued JSON replies) and a `HashingEmbedder` retriever over a two-page corpus. The
  real LLM and Sentence Transformers are exercised by the evaluation runner, not pytest.
  One exception (ADR-0004): the shipped category classifier embeds merchant names, so
  tests that categorize load `all-MiniLM-L6-v2` once. CI caches it.
- **Hand-computed expectations:** the agent test set's figures were worked out by hand.
  `tests/test_eval_dataset.py` asserts the engine matches them. Change
  `evaluation/transactions.csv` only together with both.
- **Frontend:** Vitest + Testing Library (jsdom), files beside the code as
  `*.test.ts(x)`. Mock `fetch` with `vi.stubGlobal`. `./scripts/test` runs both suites.
- **Database:** pytest uses a temporary SQLite file recreated per test.
  `tests/test_pgvector.py` runs against PostgreSQL only when `TEST_POSTGRES_URL` is set
  (CI sets it with a pgvector service).
