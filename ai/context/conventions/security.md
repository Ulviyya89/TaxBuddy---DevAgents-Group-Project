# Convention: Security

> Load when handling input, auth, secrets, dependencies, or anything that crosses a
> trust boundary. The hard rules below are non-negotiable for agents.

## Hard rules for agents

- **Never** read, print, or commit secret values (`.env`, `secrets/`, keys, tokens).
  Reference them by variable name only. `.env.example` documents names, never values.
- **Never** disable or bypass auth, validation, or TLS "temporarily" to make a test
  pass or a demo work.
- **Never** log credentials, session tokens, or personal data.
- **Never** add a new dependency without stating what it's for and why an existing
  one can't do the job.

## Defaults for all code

- **Validate at trust boundaries.** All external input (HTTP, CLI args, file uploads,
  model outputs) is validated before use.
- **Parameterize, don't concatenate**: SQL, shell commands, HTML. Injection is the
  perennial top bug class, for agents too.
- **Least privilege.** New tokens, roles, and DB users get the minimum scope that works.
- **Fail closed.** On auth or validation errors, deny and log. Don't fall through to
  the happy path.

## Project specifics

- **Synthetic data only.** No real names, SINs, bank credentials, account numbers or
  real statements in code, fixtures, seeds, logs, screenshots or prompts. If someone
  supplies real data, stop and say so instead of using it.
- **Secrets:** local `.env` (names and fake values in `.env.example`), GitHub
  Actions secrets in CI. LLM API keys and the database URL never appear in code or
  logs. A key in any commit costs marks even after deletion: if one is committed,
  stop, tell the user to revoke and rotate it, and don't push.
- **CSV uploads are untrusted input:** validate headers, dates and amounts with
  Pydantic before storing. Reject the whole file on a structural error (QA-09
  expects no partial import).
- **LLM output is untrusted input:** validate structured outputs against a schema.
  Never execute model-generated code or SQL. Tools take typed arguments and use
  parameterized queries.
- **Tax answers:** cite only URLs that came from retrieved document chunks. Never let
  the model invent a link. Show that the content is educational, not professional
  advice. The app never files taxes.
- **Agent logs** store questions, chosen tools and reasons. They hold synthetic data
  only, so this is fine. Still never log keys.
- **Authentication:** email and password, scrypt hashes, server-side sessions in an
  HttpOnly cookie (ADR-0005). Every personal-data route depends on `current_profile`
  and filters by it. Never return another profile's row: answer 404.
- TODO: a dependency audit command (`pip-audit`, `npm audit`).

Before merging security-relevant changes, run
[ai/checklists/security-review.md](../../checklists/security-review.md).
