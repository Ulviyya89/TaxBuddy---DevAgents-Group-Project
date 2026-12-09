# Contributing to TaxBuddy

1. Start a branch from the latest `main`. Use a name that identifies the change, such as `nhat/qa-documentation`.
2. Commit the files for your task with a message that explains the change.
3. Open a pull request into `main`. Describe what changed and what you tested. For a UI change, include the relevant checklist IDs and a screenshot using synthetic data.
4. Ask a teammate to review the changes. Address their feedback and merge after review.
5. When a merged change affects setup, a screen or an example, update the relevant guide and link the supporting pull request or test run.

Before you open a pull request, run `./scripts/lint` and `./scripts/test`. CI runs the same commands.

**Upgrading from a copy that had no sign-in?** Reset the local database once, because a table gained a column: `docker compose down -v` (or delete `data/taxbuddy.db`).
