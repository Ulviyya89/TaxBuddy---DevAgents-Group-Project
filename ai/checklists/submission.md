# Checklist: Submission & Demo

The graded gate before the D2L submission (2026-12-09) and the live demo
(2026-12-10). Each item maps to [ai/context/requirements.md](../context/requirements.md).
Verify it with evidence (a link, a command and its output, a file path), not memory.

## Product works end to end (25)

- [ ] Main workflow runs live: import CSV → review categories → spending view →
      Ask Buddy → Tax Learning Centre with an opened citation
- [ ] Frontend has ≥3 screens that call the API. Nothing in the demo path is mocked
- [ ] API has ≥5 endpoints with validation and clear errors, plus `/health`. Errors are logged
- [ ] Bad input doesn't crash anything: QA-03 and QA-09 pass, and a malformed question
      gets an error message, not a stack trace
- [ ] Scheduled job sends a real alert (budget, subscription or GIC maturity)

## Engineering quality (20)

- [ ] A teammate ran the README "How to run" on a fresh laptop with no extra steps
- [ ] `requirements.txt`, frontend `package.json`, `.env.example` (fake values), `.gitignore` present
- [ ] ≥8 pytest tests in `tests/` pass in GitHub Actions on `main` (link the run)
- [ ] No secret in any commit: `git log -p | grep -iE "api[_-]?key|secret|token|password"` reviewed
- [ ] Clear folders for frontend, backend and ML. Small synthetic dataset or generator script in the repo
- [ ] README has all eleven sections from `ai/context/requirements.md`, about two pages

## AI evaluation, explainability, responsible use (20)

- [ ] ML: cleaning steps, baseline, train vs test table, metric justified, threshold
      justified, confusion matrix and where the model fails. Model selected on
      validation data, test split used once
- [ ] ML explainability: top features (importance or SHAP) and 2 to 3 predictions explained in plain words
- [ ] `prompts/` holds every prompt. The main prompt improved over ≥3 versions (course rule). Each version scored on the agent test set (our way of showing the improvement)
- [ ] Agent chooses between ≥2 tools. UI shows the tool called, why, and the sources used
- [ ] Fixed output format and the no-match rule hold (QA-15)
- [ ] Agent eval: 15 to 20 questions with expected answers. Score, tool-selection
      accuracy, two worst failures and their fixes in the README
- [ ] README names where the explanations could mislead, and one risk with its mitigation

## Live demo and presentation (20)

- [ ] Workflow diagram (graded under engineering quality too) shows user, frontend, API,
      DB, ML model, LLM, tools, response, data and training flow. LLM step, tools and
      user approval point are marked. It appears in the README, the slides and the demo
- [ ] Up to 10 to 12 slides. A timed rehearsal fits in 12 minutes, leaving room for questions
- [ ] Three-minute backup recording made from the submitted build. Link in the README
- [ ] Every member speaks and is ready to answer questions about any part of the project

## Team contribution (15)

- [ ] Every member has regular commits and ≥1 reviewed, merged PR:
      `git shortlog -sn --all` and the PR list checked
- [ ] Contributions slide: each claim links ≥2 PRs or commits that support it
- [ ] `AI_USE.md` lists tools, their uses, and one case where the AI was wrong and how it was caught

## After

- [ ] Tag the submitted commit
- [ ] Anything learned the hard way → `tasks/lessons.md`
