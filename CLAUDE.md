# CLAUDE.md

<!-- Claude Code reads AGENTS.md on its own only when no CLAUDE.md exists. This import
loads it in every session either way, and leaves room for the Claude-only notes below. -->

@AGENTS.md

@tasks/lessons.md

## Claude Code

Everything above (via the imports) is tool-agnostic. This section is Claude-specific.

- **Skills and subagents** (`.claude/skills/`, `.claude/agents/`): listed for you
  at session start. Author new skills with `new-skill` from `ai/templates/skill.md`.
  Delegation policy is AGENTS.md §7.
- **Rules** (`.claude/rules/`): load automatically when you touch matching files and
  import the matching `ai/context/conventions/` file. Keep the substance there. A rule
  file is a thin pointer.
- **Hooks** (`.claude/settings.json` → `.claude/hooks/`) are enforced, not advisory:
  `Stop` runs `./scripts/lint` and `./scripts/test` when the tree has changes and
  sends failures back. `PostToolUse` runs `./scripts/format` on each edited file.
  `SessionStart` (after compaction) points you back to `tasks/todo.md`. Each is a
  no-op until `scripts/` is wired.
- **Settings** (`.claude/settings.json`): shared permissions pre-approve the
  `./scripts/*` wrappers and read-only git, and deny reads and edits of secrets.
  Personal overrides go in gitignored `settings.local.json` (copy the `.example`).

Claude-specific workflow notes:

- Plan-mode specs go to `tasks/todo.md`, per AGENTS.md §1 and §9.
- Prefer `./scripts/*` wrappers over raw stack commands: they're pre-approved, so
  fewer permission prompts.
- Long runs follow AGENTS.md §9. A user message sent mid-run amends the current
  task: fold it in and keep going, don't restart.
- Don't reproduce your internal reasoning in replies. When asked why, explain the
  choice briefly (a few sentences).
- Auto memory is personal and machine-local. Corrections the whole team should learn
  from still go to `tasks/lessons.md` via the `capture-lesson` skill.
