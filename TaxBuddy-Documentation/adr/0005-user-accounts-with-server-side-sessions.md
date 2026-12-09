# ADR-0005: User accounts with server-side sessions

- **Status:** proposed
- **Date:** 2026-12-08
- **Deciders:** Nhat (team agreement pending)

## Context

TaxBuddy started with one profile per installation and no login (ADR-0003 era). To let
several people test one server, each person needs their own profile and data, and a
request must never see another person's rows. The demo is 2026-12-10, so the change has
to be small, need no new service, and be easy to explain in the Q&A.

## Decision

People sign up and sign in with an email and a password. Each user owns one profile, and
every query for personal data filters by the signed-in profile (`current_profile` in
`backend/app/auth/deps.py`). A row that belongs to someone else is answered with 404.

- **Passwords:** hashed with the standard library's `hashlib.scrypt` and a random salt per
  password. The stored hash names its cost settings, so they can be raised later.
- **Sessions:** a random token in an HttpOnly, SameSite=Lax cookie that lasts 14 days. The
  database keeps only the token's SHA-256 in `auth_sessions`. Signing out deletes the row.
  `COOKIE_SECURE=true` marks the cookie HTTPS-only when the app is hosted.
- **Failed sign-ins:** one message for a wrong email or password. After 5 failures for an
  email in 15 minutes, sign-in for that email answers 429. The count lives in memory.

## Consequences

- Each user's accounts, transactions, alerts, Ask Buddy history and demo data are separate.
  Tests in `tests/test_auth.py` check every data route for 401 and a second user for 404.
- `agent_logs` gained a `profile_id` column. There are no migrations, so an existing local
  database must be reset once (`docker compose down -v`, or delete `data/taxbuddy.db`).
- The failure count resets when the API restarts and is per process. That is enough for
  one local or demo server, not for several API processes.
- No email verification or password reset. A forgotten password means a new account.
- Registration says when an email is taken, which tells a visitor that the email has an
  account. Sign-in doesn't. Acceptable for a demo with synthetic data.

## Alternatives considered

- **Signed tokens (JWT)** (rejected): a signed token can't be taken back before it expires,
  so signing out wouldn't really end the session, and it needs a secret key to manage.
- **bcrypt or argon2 libraries** (rejected for now): stronger defaults in some setups, but
  a new dependency. scrypt from the standard library is a recognised password hash.
- **One shared password for the whole app** (rejected by the user): simpler, but everyone
  would see the same data.
- **A hosted identity provider** (rejected): needs an external account and keys per
  member, and the app must run from the README alone.
