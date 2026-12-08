---
name: demo-check
description: >-
  Runs TaxBuddy's pre-demo check: services up (PostgreSQL, Ollama, model trained),
  then an automated smoke test of the main workflow (demo seed, duplicate-safe
  re-import, review queue, alerts, Ask Buddy figures, a cited tax answer, the QA-15
  no-match case), then the browser walk-through. Use when the user types /demo-check
  or says "is the demo ready", "rehearse the demo", "smoke test the app". It resets
  the local profile to the synthetic demo data.
disable-model-invocation: true
---

# Demo Check

The live demo is 20 marks and must not depend on luck. This skill proves the main
workflow works end to end on this machine. It **resets the local profile** (synthetic
data only, but anything entered by hand is lost). Confirm with the user if they have
data they want to keep.

## Procedure

1. **Services.** Docker Desktop running. `ollama serve` with `qwen2.5:3b` pulled.
   `ls ml/artifacts/category_model.joblib` (else `./scripts/train`). Start the app with
   `./scripts/dev` in its own terminal and wait for "VITE ready".
2. **Automated smoke test** from the repo root:
   `.claude/skills/demo-check/smoke.sh` (optional argument: the API base URL). It
   checks health, PostgreSQL, the LLM, the classifier, the demo seed, duplicate-safe
   re-import, the review queue, alerts, the QA sample figure (groceries CAD 50.00),
   a cited tax answer and QA-15's "Maple Moon County" no-match. The first tax question
   takes ~20 s while passages are indexed. Fix any FAIL before going on.
3. **Browser walk-through** at http://localhost:5173, in demo order: Overview (alerts,
   chart, budgets) → Transactions → Needs review (confirm one, correct one) → Ask
   Buddy "How much could I save?" (open "How I got this") → Tax Learning Centre
   "Tuition credits" chip (open a source link) → Settings (AI status all green, model
   card). Check light and dark, and one screen at phone width.
4. **Reset for the audience:** Settings → Load demo profile, so the review queue is
   full again.
5. **Backup:** confirm the recorded demo video plays offline, in case the live demo fails.

## Definition of done

- [ ] `smoke.sh` prints "All checks passed."
- [ ] The browser walk-through shows no error states, and no console errors in DevTools
- [ ] Profile reset to the demo data. Backup recording ready
