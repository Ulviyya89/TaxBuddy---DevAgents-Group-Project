---
name: new-prompt-version
description: >-
  Creates the next version of a TaxBuddy LLM prompt (router, finance_answer or
  tax_answer) in prompts/, switches the agent to it, re-runs the 20-question agent
  evaluation and records the scores. Use when asked to "improve the prompt", "fix
  the router", "make the agent pick the right tool", "write router.v4", or when an
  evaluation failure traces to prompt wording. Prompt files are frozen once scored:
  never edit an existing version in place.
paths: "prompts/**"
---

# New Prompt Version

The course grades prompts that improve over versions with a score for each. This skill
keeps that history honest. Rules for prompt files are in
[prompts/README.md](../../../prompts/README.md).

## Procedure

1. **Name the failure first.** Read the latest report in `evaluation/results/`
   (`agent_router.v3.md`) and write down which question IDs fail and why. A change
   without a failing case to fix is a guess.
2. **Copy, don't edit:** `cp prompts/router.v3.md prompts/router.v4.md` (or the
   answer prompt you are changing), then make the smallest change that addresses the
   failure. Keep the placeholders the code fills (`{{tools}}`, `{{today}}` for the
   router), the fixed JSON output format and the no-match rule. Synthetic examples only.
3. **Point the code at it.** The router version comes from `ROUTER_PROMPT`. Its default
   `"router.v3"` appears in `backend/app/services.py`, `api/status_routes.py` and
   `agent/agent.py` (`grep -rn '"router.v3"' backend/app`). Answer prompts are loaded
   by name in `Agent.__init__`. Change the defaults only after the new version scores
   at least as well, and update `.env.example`.
4. **Run the evaluation** (needs Ollama with `qwen2.5:3b`):
   `cd backend && ../.venv/bin/python -m app.evaluation.run_agent_eval --prompt router.v3 --prompt router.v4`.
   It writes `evaluation/results/agent_<version>.md`.
5. **Record it** in `prompts/README.md`: a row in the version table with the change,
   the reason (the question IDs it fixed or broke) and the answer/tool scores. If the
   fix was found on the same 20 questions, say so: that score overstates accuracy on
   new questions.
6. **Update the README** Evaluation section if the default version changed.

## Definition of done

- [ ] The old version file is byte-for-byte unchanged (`git diff prompts/` shows only the new file)
- [ ] `./scripts/test` passes (prompt loading and the scripted-LLM agent tests)
- [ ] `evaluation/results/agent_<new>.md` exists and its scores are in `prompts/README.md`
