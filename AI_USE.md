# AI use

How the DevAgents team used AI tools to build TaxBuddy. This file covers AI tools used
during development. The LLM inside the app is described in the README's "AI
components" section.

Add a row whenever an AI tool contributes something notable, and name the member who
used it. The course also asks for one case where the AI was wrong and how we caught it.

## Tools and what we used them for

| Member | Tool | Used for | What a person checked |
| --- | --- | --- | --- |
| Nhat | Claude Code (Claude Opus 5.5) | Adapting an AI-agent project template to this repository: `AGENTS.md`, `ai/`, `.claude/`, checklists, and the course requirements in `ai/context/requirements.md` | Reviewed the generated files against the proposal and the course brief |
| Nhat | Claude Code (Claude Opus 5.5) | Drafting the calculation engine, agent, tools, prompts, RAG ingestion and evaluation runner in `backend/app/`, and their tests | Expected figures in the agent test set were computed by hand, not by the code under test. The evaluation was run against the real local model |
| Nhat | Claude Code (Claude Opus 5.5) | First drafts of the rest of the app so the whole workflow could be tested end to end: database models, CRUD API, CSV import and alerts job. Synthetic training data, model comparison and MLflow. The React design system and all nine screens. Scripts, CI and the per-folder `AGENTS.md` guides | Each draft goes to the member who owns that area (per the README's team table) to review, change and merge through their own PR. Checked by running the app against PostgreSQL and the local LLM, screenshots of every screen at desktop and phone width, and the pytest and Vitest suites (133 and 34 tests on 2026-12-07) |
| Nhat | Claude Code (Claude Opus 5.5) | The backup demo video (a scripted browser recording of the demo profile, narrated with macOS text-to-speech). A plain-language and contrast pass on the UI. An audit of every calculation, which fixed refunds, partial-month savings averages and net worth, and added `tax_answer.v2` | Tests written to fail before each fix. The 20-question evaluation re-run with the real local model (20/20). Screenshots at desktop and phone width. Still to check by the team: watch the video against the live app and re-run QA-06, QA-12, QA-13, QA-15 and QA-16 |
| Nhat | Claude Code (Claude Opus 5.5) | Classifier: added the Personal category and 10 to 14 more merchants per category (6,000 rows) to the synthetic data. Keyword-hint, amount-size and merchant-name-embedding features (ADR-0004). A review threshold chosen on unseen merchants. Fixed `ml/train.py` keeping its own category list (it silently dropped Personal) and crashing when no test row fell below the threshold | Decisions made on validation and train-only folds. The test split was scored once after the changes, and the README says it was also seen after the first Personal retrain. AI was wrong twice: it retrained before noticing the 97 dropped rows, and its amount token first broke the baseline's money-in check and leaked rows across the split (validation F1 1.000), both caught on development data and covered by tests |
| Nhat | Claude Code (Claude Opus 5.5) | Receipt scanning with Muse Ember: image input in the LLM client, the `receipt_extract.v1` prompt, the receipt reader and its two endpoints, the Scan receipt sheet, 8 synthetic receipt photos and the receipt evaluation, and a USD 2.00 spending limit on paid evaluation runs | Tests first (24 pytest, 2 Vitest). The reader checks every value the model returns and the user confirms the draft before saving. Scored on synthetic receipts that include a prompt-injection line and a missing total |
| Nhat | Claude Code (Claude Opus 5.5) | Training the category model on Emmanuel's dataset as well as the app's: a label mapping (his `Utilities & Phone` split by merchant), `ml/compare_datasets.py` to compare app-only, Emmanuel-only and combined training on four held-out sets, and the retrain | The comparison was run before switching and its numbers are in the README. The combined model was chosen with its cost stated: lower macro F1 on the app's own unseen merchants (0.700 → 0.657). The Rogers and Bell mapping is a judgement call for the team to check. Tests for the mapping and the merchant hold-out |
| Nhat | Claude Code (Claude Opus 5.5) | User accounts: sign-up and sign-in screens, scrypt password hashes, server-side sessions, and scoping every data route, Ask Buddy and the alerts job to the signed-in user (ADR-0005) | The AI found while reading the code that "Delete all data" and the alerts' duplicate check worked across all users, and fixed both. 30 new pytest tests (401 on every data route, a second user gets 404) and 6 Vitest tests. A live run against a real server: sign-up, demo data, a second user seeing nothing, sign-out, the attempt limit |

## A case where the AI was wrong

### Recurring payments missed a subscription

**What happened:** Claude Code wrote the merchant-name cleanup for recurring-payment
detection so that it removed digits from bank descriptions. Spotify's reference codes mix
letters and digits (`SPOTIFY P1A2B3`, then `SPOTIFY P4C5D6`), so each month's charge
became a different merchant (`spotify p a b`, `spotify p c d`) and the subscription was
never detected. The unit tests written alongside the code passed, because they used
Netflix, whose reference is all digits.

**How it was caught:** the expected answers for the agent test set were worked out by hand
from `evaluation/transactions.csv` before the code was checked against them. The test
`tests/test_eval_dataset.py` expected four recurring payments and the code found three.

**Fix:** words that contain any digit are now treated as reference codes and dropped
(`backend/app/finance/recurring.py`), with a regression test for mixed codes.

**What we learned:** tests written by the same tool, at the same time as the code, share
its blind spots. Expected values worked out independently are what found the bug.

### Template copy skipped files

**What happened:** While copying the template into this repo, Claude Code excluded
`README.md` to protect our project README. The exclude pattern matched every
`README.md` in every folder, so the guides in `ai/`, `scripts/` and other folders were
silently left out.

**How it was caught:** the next command, which read `ai/README.md`, failed with "No
such file or directory". The missing files were then copied individually, and a link
check over all Markdown files confirmed nothing else was missing.

**What we learned:** check that a bulk copy actually produced the expected files, instead
of assuming the command did what was intended.

### A low-confidence guess raised a false budget alert

**What happened:** Claude Code wired the category model into the import so that every
row got the model's best guess, with a `needs_review` flag below the confidence
threshold. The calculation engine read the category but not the flag. A 20%-confidence
guess that an Etsy purchase was Transport counted toward the Transport budget, and the
dashboard warned "Transport is over budget". All automated tests passed.

**How it was caught:** a browser walk-through of the demo profile: the alert didn't
match the transactions shown on the same screen.

**Fix:** a row that needs review now counts as uncategorized in every calculation until
the user confirms it (`to_transaction` in `backend/app/db/source.py`), with a test that
an unconfirmed suggestion doesn't reach the totals.

**What we learned:** a confidence threshold only protects the user if every consumer of
the prediction respects it. Look at the running app, not just the tests.
