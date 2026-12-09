# Convention: Git Workflow

> Load when committing, branching, or opening a PR. These rules apply to humans and
> agents alike. The "Agents specifically" section adds the extra guardrails for
> automated actors.

## Branches

- `main` is always releasable. Work happens on short-lived branches.
- Naming: `<your-name>/<slug>`, e.g. `ulviyya/qa-documentation`.

## Commits

- Small, atomic commits. Each message explains **why**, not just what.
- Format: a short imperative summary ("Fix README links to the documentation
  folder"). No prefix scheme.
- Never commit secrets, `.env` files, or generated artifacts.

## Pull requests

- Fill in the template at `.github/PULL_REQUEST_TEMPLATE.md`, including how the
  change was verified.
- Complete [ai/checklists/pre-merge.md](../../checklists/pre-merge.md) before
  requesting review.
- Every PR is reviewed by a teammate before merge. The course grades every member's
  commits and reviewed PRs, and checks the contributions slide against Git history. For a UI change, list the QA checklist IDs and attach a screenshot that
  uses synthetic data.
- When a merged change affects setup, a screen or an example, update the README, the
  user guide or the QA checklist in the same PR.

## Agents specifically

- **Commit or push only when the user asks.** Never assume.
- Never push directly to `main`. Never force-push. Never rewrite published history.
- Never amend or revert commits you didn't create.
- Disclose agent involvement per the PR template's "AI assistance" section, and add
  notable uses to `AI_USE.md`.
- Commit under the Git identity of the member driving the session, never another
  member's: authorship is graded. Keep the agent's co-author trailer.
- Stay within the member's own area unless they ask otherwise. A teammate's file
  changed by an agent still needs that teammate's review.
