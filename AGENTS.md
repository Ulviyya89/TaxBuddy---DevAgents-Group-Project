# AGENTS.md

Canonical instructions for **every** coding agent working in this repository: Claude
Code, Codex, Gemini CLI, Cursor, Copilot, and whatever comes next. The tool-specific
entry files (`CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`) are thin
adapters that import or point to this file. **Edit agent behavior here, once.**

This file loads in every session, so it holds only what an agent can't learn by
reading the repo: commands, where knowledge lives, and how to work. The product,
team and contributing steps are in [README.md](README.md).

## Project Snapshot

- **What this is:** TaxBuddy, a capstone app (team DevAgents) for newcomers,
  international students and young workers in Ontario: track spending, paycheques and
  savings, ask spending questions (Ask Buddy), and learn federal/Ontario tax with
  citations to official sources (Tax Learning Centre).
- **Stack:**
  - frontend: React 19 + Vite + TypeScript + Tailwind CSS v4 in `frontend/`
  - backend: FastAPI + Pydantic + SQLAlchemy in `backend/app/` (Python 3.11+)
  - database: PostgreSQL 17 + pgvector in Docker (`docker-compose.yml`, SQLite fallback)
  - ML: a scikit-learn classifier trained in `ml/` and tracked in MLflow
  - RAG: Sentence Transformers
  - agent: a local LLM through Ollama (`qwen2.5:3b`, any OpenAI-compatible API works)
    driving four Python tools
  - checks: pytest + Vitest, ruff + `tsc`
- **Status:** every proposal feature is built and runs with `./scripts/dev`. Each area
  has its own guide: [backend/AGENTS.md](backend/AGENTS.md),
  [frontend/AGENTS.md](frontend/AGENTS.md), [ml/AGENTS.md](ml/AGENTS.md). Deliverables:
  D2L submission 2026-12-09, live demo 2026-12-10, graded on the rubric in
  `ai/context/requirements.md`.
- **Graded, so don't trade away:** every member needs their own commits and reviewed
  PRs. Prompts live as versioned files in `prompts/`. AI answers show their source,
  the tool used and why. The app must run from the README alone.
- **Non-negotiables:** synthetic data only (never real names, SINs, bank credentials
  or statements). Financial figures come from Python calculations, never from the LLM.
  Every tax answer cites a retrieved official CRA or Ontario government source, or
  says it lacks evidence. The app educates and never files taxes or gives
  professional advice. Details: `ai/context/conventions/security.md`.
- **Spelling:** Canadian English in UI copy and docs ("paycheque", "behaviour").

## Commands

Always use these wrappers: never guess raw stack commands. They are the uniform verbs
of this repo and cover both the Python side and the frontend. CI runs the same ones.

| Verb | Command | Notes |
| --- | --- | --- |
| Setup | `./scripts/setup` | `.venv` + Python deps, `npm ci`, `.env` from the example (idempotent) |
| Dev | `./scripts/dev` | PostgreSQL in Docker, API on :8000, UI on http://localhost:5173 |
| Test | `./scripts/test` | pytest + Vitest. Args run only pytest (`./scripts/test tests/test_ml.py`) |
| Lint | `./scripts/lint` | ruff + `tsc`, read-only |
| Format | `./scripts/format` | ruff format in place. Optional file args (frontend has no formatter) |
| Build | `./scripts/build` | Type-check and bundle the frontend into `frontend/dist/` |
| Train | `./scripts/train` | Regenerate synthetic labelled data and retrain the classifier (deterministic) |

## Context Loading Policy

Keep context lean. Pull depth only when the task needs it:

1. **Always:** this file.
2. **Session start:** read `tasks/lessons.md` (past corrections).
3. **Working in `backend/`, `frontend/` or `ml/`:** that folder's `AGENTS.md` (Claude and
   Gemini load it through the folder's `CLAUDE.md` / `GEMINI.md`).
4. **Architectural or cross-module change:** read `ai/context/architecture.md` and
   check `TaxBuddy-Documentation/adr/` before proposing structural changes.
5. **Planning work, scoping a feature, or preparing the submission:** read
   `ai/context/requirements.md` (graded requirements and rubric).
6. **Naming things / domain logic:** read `ai/context/domain.md` and use its terms.
7. **Writing code, tests, prompts, commits:** follow the matching file in
   `ai/context/conventions/`.
8. **Before declaring done:** verify against `ai/checklists/pre-merge.md` (plus
   `security-review.md` when a trust boundary is touched, and `submission.md`
   before the submission or demo).

---

# Coding Agent Guidelines

A unified working contract: how to think, how to change code, and how to verify you're done.

## Core Principles

- **Simplicity first.** Minimum code that solves the problem. No speculative features, no abstractions for single-use code, no "flexibility" that wasn't requested.
- **Root causes, not patches.** Fix the cause of a bug, not its symptom, and leave no temporary workarounds behind: a patch that hides a bug makes the next one harder to find.
- **Minimal impact.** Every changed line should trace directly to the request. Don't introduce bugs by improving things that weren't broken.
- **Docstrings are an interface.** Write clear, accurate docstrings for functions and tools: agents decide how to call code from them.

## 1. Think Before Coding

Don't assume. Don't hide confusion. Surface tradeoffs.

- State assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them: don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

For non-trivial tasks (3+ steps or architectural decisions), enter **plan mode**: write a detailed spec to `tasks/todo.md` with checkable items, verify the plan with the user, then implement. If something goes sideways mid-task, **stop and re-plan** rather than pushing through.

## 2. Simplicity in Practice

- No features beyond what was asked.
- No error handling for impossible scenarios.
- If you wrote 200 lines and it could be 50, rewrite it.
- For non-trivial changes, pause and ask: *"Is there a more elegant way?"* If a fix feels hacky, redo it cleanly. (Skip this for simple, obvious fixes: don't over-engineer.)

The test: *"Would a senior engineer say this is overcomplicated?"* If yes, simplify.

## 3. Surgical Changes

Touch only what you must. Clean up only your own mess.

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it: don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that **your** changes made unused.
- Don't remove pre-existing dead code unless asked.

## 4. Goal-Driven Execution

Define a finish line that a command can check.

Every task needs a finish line. If the request doesn't state one, write it down before
starting: "Done means: every endpoint uses the new client, the old client is deleted,
and the suite passes."

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass."
- "Fix the bug" → "Write a test that reproduces it, then make it pass."
- "Refactor X" → "Ensure tests pass before and after."

For multi-step tasks, state a brief plan:

```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

A check that comes back pass/fail lets you finish on your own instead of the user
acting as the test suite. "Make it work" gives you nothing to run.

## 5. Verification Before Done

Never mark a task complete without proving it works.

- Run the checks the task defined (tests, lint, build). Diff behavior between main and
  your changes when relevant.
- Report evidence, not confidence: the command you ran and what it printed.
- Mark anything you couldn't confirm, and say where you looked. Unverified claims
  must never read like verified ones.

## 6. Autonomous Bug Fixing

When given a bug report: just fix it. Don't ask for hand-holding.

- Point at logs, errors, failing tests, then resolve them.
- Zero context-switching required from the user.
- Go fix failing CI tests without being told how.

## 7. Subagent Strategy

Delegate only when it pays for itself: each subagent starts cold and costs its own
tokens.

- **Delegate** large, independent, parallel work (a wide multi-file investigation,
  one unit per subagent in an audit: see `ai/prompts/fan-out-audit.md`), or work
  whose output is long and you won't need again (a full test run).
- **Work directly** on anything you can finish in a handful of tool calls, on
  sequential steps that share context, and on single-file edits.
- **A fresh reviewer is the exception worth paying for:** one that never saw your
  reasoning catches what you can't. Don't spawn subagents just to re-check your own
  work otherwise.
- If one subagent can do the job, use one.
- A subagent's report is a claim, not a fact: check its evidence (file:line, command
  output) before accepting it.

## 8. Self-Improvement Loop

After a user correction:

1. Record the pattern in `tasks/lessons.md` as a rule a future agent could be caught
   violating.
2. If the rule is durable, move it to its real home and drop it from lessons: a
   convention file in `ai/context/conventions/`, a skill for a procedure, or (when it
   must hold with zero exceptions) a hook or permission rule.
3. Read `tasks/lessons.md` at the start of each session.

## 9. Long Runs: When to Continue, When to Stop

- When a step doesn't need the user's input, keep going. Put status notes in the same
  message as your next action. Don't stop just to report progress.
- Stop and ask only when you can't continue without the user (plan approval for
  non-trivial tasks counts), or before anything destructive: deleting data,
  force-pushing or rewriting history, or changing anything outside this repository.
- Keep progress in `tasks/todo.md` and check items off as each one finishes. Close the
  task with its review section. The file outlasts the context window, and it shows
  status without reading the chat.
- End a long run with **Needs from you** first (decisions and approvals that block
  progress), then what changed, how it was verified, and what is still unconfirmed.
