---
name: wire-stack
description: >-
  Wires the scripts/ command wrappers (setup, dev, test, lint, format, build) to
  a real stack and enables CI. Use when adopting this template for a project, or
  whenever a script still exits with its TODO stub. Trigger phrases: "set up this
  template", "wire the scripts", "initialize this repo for <stack>", "scripts/test
  says TODO".
---

# Wire the Stack

Turn the template's deliberately-failing script stubs into working uniform verbs.
This is step one of template adoption: agents, CI, and half the checklist items
depend on these six scripts working.

## Procedure

1. **Confirm the stack**: language, package manager, test runner, linter, formatter,
   build tool. Infer from existing manifests (`package.json`, `pyproject.toml`,
   `go.mod`, `Cargo.toml`, …) if present. If nothing is stated or inferable, ask.
   Don't guess a stack.
2. **Wire each script** in `scripts/`. Replace the stub's `echo`/`exit 1` lines with
   real commands, keeping the contract from [scripts/README.md](../../../scripts/README.md):
   - keeps `set -euo pipefail` and the `cd "$(dirname "$0")/.."` preamble
   - non-interactive, no watch modes
   - `test` forwards `"$@"` so focused runs work
   - `format` formats only the given files when called with arguments (the
     format-after-edit hook calls `./scripts/format <file>`), everything otherwise
   - exit code is the API: 0 = success
3. **Verify each verb** by running it:
   - `setup` twice: second run must succeed too (idempotent)
   - `test`, `lint`, `format`, `build`: run and confirm real tool output, not the TODO message
   - `dev`: starts, then stop it
4. **Confirm the hooks switched on.** The hooks in `.claude/settings.json` skip
   themselves while a stub still carries its `TODO(scripts/` marker. Once wired, the
   `Stop` hook runs lint and tests whenever the tree has changes, and the
   `PostToolUse` hook formats each edited file. If the suite is too slow to run at
   every stop, point `.claude/hooks/stop-checks.sh` at a faster subset.
5. **Enable CI**: in `.github/workflows/ci.yml`, add the toolchain setup step and
   switch `workflow_dispatch` to the commented `push`/`pull_request` triggers.
6. **Offer code intelligence** for typed languages: suggest the user run
   `/plugin install <lang>-lsp@claude-plugins-official` (e.g. `typescript-lsp`) and
   add it to `enabledPlugins` in `.claude/settings.json` so the team gets it. It needs
   the language server binary installed locally.
7. **Update the always-on facts**: fill the Stack line of the Project Snapshot in
   `AGENTS.md`. If you added a new verb (e.g. `migrate`), add its row to the AGENTS.md
   Commands table and `scripts/README.md`. Point `paths:` in `.claude/rules/` at the
   real source and test locations.

## Definition of done

- [ ] All six scripts run their real commands: `grep -rl "TODO(scripts" scripts/` returns nothing
- [ ] `./scripts/test` executes the actual runner (fine if 0 tests yet)
- [ ] `./scripts/setup` ran twice cleanly
- [ ] CI workflow has toolchain setup and push/PR triggers enabled
- [ ] AGENTS.md Snapshot/Commands and `.claude/rules/` `paths:` reflect reality
