---
name: update-context
description: >-
  Updates ai/context/ and the instruction files so they match the code after a
  change. Use at the end of any change that alters what agents need to know: modules
  or directories added/moved/removed, a new dependency or external service, changed
  commands, renamed domain concepts, or a new convention adopted. Also use when the
  pre-merge checklist's "knowledge upkeep" items can't be checked off.
---

# Update Project Context

The template's core bargain is that `ai/context/` tells agents the truth. This skill
runs the diff-driven audit that keeps it true after a meaningful change.

## Procedure

1. **List what changed** at knowledge level (not line level): from `git diff --stat`
   and the task itself, note new/moved components, new dependencies, new terms, new
   rules, changed commands.
2. **Route each item to its one home** and update it there, nowhere else:

   | Change | Home |
   | --- | --- |
   | Component added/moved/removed | `ai/context/architecture.md` tables. `README.md` layout if top-level. `paths:` in `.claude/rules/` if the moved code had a rule |
   | New external dependency/service | `ai/context/architecture.md` → External dependencies |
   | New invariant ("must never break") | `ai/context/architecture.md` → Invariants |
   | Domain concept introduced/renamed | `ai/context/domain.md` glossary |
   | Convention adopted/changed | Matching file in `ai/context/conventions/` |
   | Structural decision with rejected alternatives | ADR: use the `write-adr` skill |
   | Command/verb changed | `AGENTS.md` Commands table + `scripts/README.md` |

3. **Delete as you go**: remove lines the change made false, and any `TODO:` markers
   this change resolves. Stale truth is the failure mode, not missing detail.
4. **Respect the budget**: `AGENTS.md` is always loaded, so facts go in `ai/context/`
   unless they're needed on literally every task, and only facts an agent couldn't
   learn by reading the code.
5. **Audit instruction files** when this change edited `AGENTS.md`, `CLAUDE.md`,
   `.claude/rules/`, skills, or agents: in Claude Code, run `/doctor prompt-audit` (it
   flags wording written for older models, references to missing files, and
   contradictions) and apply the findings that hold up.

## Definition of done

- [ ] The "Knowledge upkeep" section of `ai/checklists/pre-merge.md` passes honestly
- [ ] No statement in `ai/context/`, `AGENTS.md`, or `README.md` is contradicted by the code
- [ ] Nothing was added in two places
