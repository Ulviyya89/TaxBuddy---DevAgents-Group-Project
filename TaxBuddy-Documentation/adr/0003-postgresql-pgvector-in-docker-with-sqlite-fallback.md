# ADR-0003: Store app data in PostgreSQL + pgvector run by Docker Compose, with a SQLite fallback and no migrations yet

**Status:** proposed (needs team agreement)
**Date:** 2026-12-06

## Context

The proposal names PostgreSQL for app data and pgvector for tax-passage embeddings.
The rubric requires the full system to run from the README on a fresh laptop, and a
Docker setup earns a bonus mark. Team members use Macs without a local PostgreSQL
install. The tests must run in seconds on any machine and in CI. The schema is still
changing weekly before the 2026-12-09 submission, and there is no production data to
preserve: every profile is synthetic and can be re-seeded with one click.

## Decision

We will run PostgreSQL 17 with pgvector from `docker-compose.yml` (port 5433, started
by `./scripts/dev`), reach it through SQLAlchemy 2 with psycopg 3, and store money as
integer cents. When Docker isn't running, the same models run on a SQLite file
(`data/taxbuddy.db`) with an in-memory vector index. The pytest suite always uses a
temporary SQLite file, and one test exercises pgvector when `TEST_POSTGRES_URL` is set
(CI provides it). The schema is created with `create_all` at startup. We will not
add a migration tool before the submission.

## Consequences

**Easier:**

- One command starts the database. Nobody installs PostgreSQL by hand.
- Tests need no database server, so the suite stays fast and runs anywhere.
- The same SQLAlchemy models serve both engines. The vector store is chosen at startup.

**Harder / we accept:**

- Docker Desktop is a prerequisite for the full setup (SQLite works without it).
- SQLite and PostgreSQL differ (types, locking), so a few behaviours are only checked
  in CI's pgvector test and the live demo.
- Without migrations, changing a column means resetting the local database
  (`docker compose down -v`) and re-seeding. Fine for synthetic data. Alembic is the
  next step if real users ever store data.

## Alternatives considered

- **Local PostgreSQL install (Homebrew)** (rejected): an extra unlisted setup step on
  every laptop, which the rubric penalizes.
- **SQLite only** (rejected): the proposal commits to PostgreSQL and pgvector, and
  in-process vector search would not show the database design the course grades.
- **Hosted PostgreSQL (free tier)** (rejected): needs an account and a secret per
  member, and the demo would depend on the network.
- **Alembic migrations now** (deferred): schema churn before submission would mean
  rewriting migrations daily for data that is reset anyway.
