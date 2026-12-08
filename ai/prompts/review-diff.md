# Prompt: Review a Diff Before Human Review

**Use when:** a branch is ready for a human reviewer and you want the agent to catch
problems first.
**Fill in:** `{base}`: the branch to diff against (usually `main`).

---

Review the diff on this branch against {base}. Report every correctness bug, security
issue, missing test, and convention violation you find. Don't filter for severity.
For each one, give:

- **blocking** or **non-blocking** (blocking = you'd stop the merge for it),
- the file and line,
- why it's wrong,
- how to show it fails (an input, a test, or a command that shows the failure).

Judge against `AGENTS.md` and `ai/context/conventions/`. Skip style nits that
`./scripts/lint` and `./scripts/format` already handle, and don't suggest refactors
the change doesn't need. List blocking findings first. If you suspect a problem but
couldn't confirm it, mark it unconfirmed and say what you checked. If you find
nothing, say so in one line.
