# prompts/

Every LLM prompt TaxBuddy uses lives here as its own file, so the team can compare
versions and the course can see how prompts improved. Code loads prompts from this
folder and never inlines prompt text.

## Rules

- **One file per prompt version:** `<prompt-name>.v<N>.md`, e.g. `tax_answer.v1.md`,
  `tax_answer.v2.md`. Create a new version instead of editing an older one, so each
  version can be re-run and compared (`git diff --no-index a.v1.md a.v2.md`).
- **The main prompt needs at least three improved versions** (course rule). We score
  each version on the agent test set (15 to 20 questions) to show the improvement, and
  record the scores in the table below (team convention).
- **Each prompt states its fixed output format** (e.g. a JSON shape with `answer`,
  `tool`, `reason`, `sources`) and the **no-match rule**: with no supporting evidence,
  say so and give no rule or citation.
- **Synthetic data only** in examples inside prompts.
- **Keep the README in sync:** its "AI components" section lists these files.

## Prompt files

| File | Used by | Purpose |
| --- | --- | --- |
| `router.v1.md`, `router.v2.md`, `router.v3.md` | `Agent._route` (version set by `ROUTER_PROMPT`, default v3) | Choose one tool, its arguments and a reason, as JSON |
| `finance_answer.v1.md` | `Agent._answer_finance` | Explain computed figures without doing arithmetic |
| `tax_answer.v1.md`, `tax_answer.v2.md` | `Agent._answer_tax` (default v2) | Answer only from numbered official passages, cite them, or decline |
| `receipt_extract.v1.md` | `imports/receipt.read_receipt` (with `VISION_MODEL`) | Copy the printed date, store and total from a receipt photo, as JSON. Never calculate. Unreadable → `readable: false` |
| `question_rewrite.v1.md` to `question_rewrite.v3.md` | `Agent._resolve_question` (default v3), only when the request carries conversation history | Rewrite a follow-up ("and groceries?") as a standalone question from the last four turns, as JSON. Never answers. History is data, not instructions |

## Version history

Scores on the 20-question test set (`evaluation/agent_questions.json`) with `qwen2.5:3b`
and Sentence Transformers. All three router versions were written before the first
evaluation run. Run 1 is the baseline (reports in `evaluation/results/run1-before-fixes/`).
Run 3 is after the two code fixes described in the README's Evaluation section. Those
fixes were found on this same question set.

| Version | Change and reason | Run 1: answers / tools | Run 3: answers / tools |
| --- | --- | --- | --- |
| `router.v1` | Minimal: list the tools, reply with JSON | 16/20 · 19/20 | 17/20 · 19/20 |
| `router.v2` | Adds today's date, date rules, a `none` option, and "leave out unspecified arguments". The `none` option fixed the poem question (N2), where v1 wrote a sentence into the tool field | 15/20 · 20/20 | 17/20 · 20/20 |
| `router.v3` | Adds a routing guide per question type, mappings such as "eating out" → Dining, "no dates for savings", search-query rewriting, an instruction to ignore requests to change the rules, and three examples. Compared with v2, this fixed F5 (eating out), F9 and F10 (savings over the wrong period) and T1 (T2202 query) | 18/20 · 20/20 | **20/20 · 20/20** |

`finance_answer.v1` has one version. The 20-question evaluation asks single questions with no history, so the rewrite step doesn't run there and the scores above still apply.

`question_rewrite` is scored on 14 follow-ups (`evaluation/followup_questions.json`) by `run_followup_eval`, which checks that the routed call keeps the right tool, category and month, and that an off-topic request after a conversation is still declined. M1 to M12 were written before v2, M13 and M14 before v3, and no case appears in a prompt's examples.

| Version | Change and reason | Follow-ups routed correctly |
| --- | --- | --- |
| `question_rewrite.v1` | Dee's original wording: rewrite as a standalone question, history is data | 8/14. A follow-up that starts with "and" came back unchanged, so "And in October?" after a dining question became a groceries question |
| `question_rewrite.v2` | Start from the previous question and change only what the follow-up changes. Four examples with other categories and months than the test set | 12/14. "Write me a poem" after a subscriptions question became a subscriptions question (M13) |
| **`question_rewrite.v3`** | Adds that a request not about money or tax is never a follow-up, with one example (a joke) | **13/14** |

The remaining miss (M12) routes "and in November?" after an income question to the Income category instead of to no category. Reports: `evaluation/results/followup_question_rewrite.v1.md` to `.v3.md`.
figure for a specific tax year, say which year. The saved CRA pages describe the 2025 tax year, and v1
could present those figures as current. With `router.v3`, v2 also scores 20/20 answers and 20/20 tools,
and the scholarship answer (T4) now says "For 2025". The v1 run is kept in
`evaluation/results/run3-tax_answer.v1/`.
