# Review instructions

Read by Claude Code's Code Review service on pull requests (from the default branch,
so merge changes here first). Project rules that apply to all work, reviews included,
belong in `AGENTS.md`. Keep this file to what changes review behavior.

## What Important means here

Reserve Important for findings that break behavior, leak data or secrets, or skip a
gate in `ai/checklists/pre-merge.md`: incorrect logic, missing tests for new
behavior, secrets or real `.env` values in the diff, and unvalidated input at a trust
boundary (see `ai/context/conventions/security.md`). Naming and refactoring
suggestions are Nit at most.

## Cap the nits

Report at most five Nits per review.

## Do not report

- Anything `./scripts/lint` or `./scripts/format` already enforces
- Template placeholders marked `TODO` in `ai/context/` and `AGENTS.md`

## Always check

- A bug fix comes with a test that reproduces the bug
- Commands use the `./scripts/*` wrappers, not raw stack commands
- A change to commands, architecture, or conventions also updates `AGENTS.md` or
  `ai/context/`
- Behavior claims cite `file:line` in the source, not an inference from naming
- Prompts are loaded from `prompts/`, never inlined. An edited prompt is a new version file
- AI answers shown in the UI carry their source, tool and reason (or confidence)
- Fixtures, seeds and screenshots use synthetic data only
