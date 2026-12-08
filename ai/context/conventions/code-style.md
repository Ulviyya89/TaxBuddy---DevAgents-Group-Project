# Convention: Code Style

> Load when writing or reviewing code. Formatting is a machine's job:
> `./scripts/format` owns whitespace. This file covers what formatters can't.

## Universal rules (any language)

- **Clarity over cleverness.** Optimize for the next reader, who has no context.
- **Small units.** A function does one thing. If you need "and" to describe it, split it.
- **Names carry meaning.** Use glossary terms from [domain.md](../domain.md). Avoid
  abbreviations that aren't in the glossary.
- **Errors are handled or propagated, never swallowed.** No empty catch blocks. No
  logging-and-continuing past a broken invariant.
- **Comments explain *why*, not *what*.** If the code needs a "what" comment, rewrite
  the code.
- **Docstrings on public surfaces.** Every exported function/class states what it
  does, its inputs/outputs, and failure modes: agents rely on these to call code
  correctly.

## Stack-specific rules

- **Money:** store and compute amounts as `Decimal` (Python) or integer cents, never
  binary floats. Format as CAD with two decimals. QA checks that cents survive import.
- **Python (backend, ML, agent):** type hints on public functions. Pydantic models at
  API boundaries. Financial calculations are pure functions that tests can call
  directly.
- **Agent tools:** each tool's docstring states when to call it, its inputs and its
  output shape. The LLM chooses tools from these docstrings. Every agent response
  records the tool called, the reason, and the sources, so the UI can show them.
- **Prompts:** never inline a prompt string in code. Load it from `prompts/` (rules in
  [prompts/README.md](../../../prompts/README.md)).
- **API:** every endpoint validates input with Pydantic and returns a clear error
  message. Errors are logged. `/health` stays working.
- **React (frontend):** shared UI components for repeated patterns. UI copy uses the
  glossary terms and Canadian spelling.
- **Python tooling:** ruff, configured in `ruff.toml` (rules E, F, I, B, UP, 110-char
  lines). `./scripts/lint` must pass. `./scripts/format` fixes formatting and imports.

## Tooling

| Concern | Owner |
| --- | --- |
| Formatting | `./scripts/format` (never hand-format) |
| Static checks | `./scripts/lint` |
