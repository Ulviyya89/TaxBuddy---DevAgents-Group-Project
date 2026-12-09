---
name: add-agent-tool
description: >-
  Adds a new Python tool the TaxBuddy agent (Ask Buddy / Tax Learning Centre) can
  choose, with its arguments model, routing description, number guard, tests,
  evaluation questions and UI label. Use when asked to "add a tool", "let Ask Buddy
  answer questions about X", "give the agent a new capability", or when a question
  type keeps routing to `none`. For changing how the router prompt words its choice,
  use new-prompt-version instead.
paths: "backend/app/agent/**"
---

# Add an Agent Tool

Produces a tool the router can pick, whose numbers come from Python and whose answer
the UI can trace. The rules it must keep are in
[backend/AGENTS.md](../../../backend/AGENTS.md) and the invariants in
[ai/context/architecture.md](../../../ai/context/architecture.md).

## Procedure

1. **Compute in the engine first.** Put any new calculation in `backend/app/finance/`
   as a pure function over `TransactionSource` data, export it from
   `finance/__init__.py`, and unit-test it in `tests/test_finance.py` with
   hand-computed expectations (reuse the QA sample purchases where they fit).
2. **Write the tool** in `backend/app/agent/tools.py`:
   - an arguments model subclassing `_Args` (it ignores extra keys the LLM invents),
     like `SpendingArgs` / `PeriodArgs`: dates as `date`, and optional whatever the
     user may not say.
   - a `_<name>(source, args) -> ToolResult` whose `data` holds **every figure** the
     explanation may mention (as `to_jsonable` output) and whose `summary` is a fixed
     sentence built from those figures (it is the fallback answer when the LLM fails
     the guard).
   - a `Tool(...)` entry in `build_tools`. The description is what the router reads
     through `{{tools}}`: say what it returns and the questions it is for, in the
     user's words. Distinguish it from the neighbouring tools.
3. **Routing.** Router prompts are frozen once scored. If the new tool needs routing
   guidance or an example, write the next router version with the
   `new-prompt-version` skill rather than editing `router.v3.md`.
4. **Test without a model** in `tests/test_agent.py`: queue the router's JSON and an
   explanation in `ScriptedLLM` via `make_agent`, then assert the tool ran, the
   response's `tool.name`/`reason`, its `data`, and that an explanation with a wrong
   figure is replaced by the summary.
5. **Evaluation.** Add 1 to 2 questions to `evaluation/agent_questions.json` with
   `expected_tools` and `expect_all` figures you computed by hand. Keep the set at
   15 to 20 questions (replace a weaker one if needed). `tests/test_eval_dataset.py`
   checks the expected figures against the engine.
6. **UI.** Add the display name to `TOOL_NAMES` (and any new figure keys to
   `FIGURE_LABELS`) in `frontend/src/pages/ask/AnswerCard.tsx`. Add a suggestion chip
   in `AskBuddyPage.tsx` if it is a headline use.
7. **Docs.** Add a row to the README's agent tools table.

## Definition of done

- [ ] `./scripts/test` and `./scripts/lint` pass
- [ ] With Ollama running, the agent evaluation (`cd backend && ../.venv/bin/python -m app.evaluation.run_agent_eval --prompt router.vN`) picks the new tool for its questions. Scores recorded in `prompts/README.md` if a prompt changed
- [ ] In the browser, Ask Buddy's "How I got this" shows the new tool's name, reason and figures

## Example

"Let Ask Buddy tell me my biggest expense last month" → engine function
`largest_expenses(transactions, start, end, top)` → tool `largest_expenses` with
`PeriodArgs` → test with a scripted router reply → question F11 expecting `"950.00"`.
