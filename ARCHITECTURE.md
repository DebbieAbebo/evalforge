# EvalForge — Architecture Decision Record

This document captures the key architectural decisions made in Phase 1, the reasoning behind each, and the explicit tradeoffs accepted. It is intended to be a living document — updated whenever a significant architectural choice is made.

---

## System Overview

EvalForge is a self-hosted REST API for LLM evaluation. At its core it does three things:

1. **Ingest** structured evaluation datasets (prompt + expected output pairs)
2. **Score** model outputs against those datasets using configurable scoring strategies
3. **Persist** run history so teams can track accuracy regressions across model versions

```
Client (curl / SDK / CI pipeline)
         │
         ▼ HTTP
┌────────────────────┐
│    FastAPI App     │
│  ┌──────────────┐  │
│  │  API Routes  │  │  ← HTTP only, no logic
│  └──────┬───────┘  │
│         │          │
│  ┌──────▼───────┐  │
│  │   Services   │  │  ← All business logic here
│  └──────┬───────┘  │
│         │          │
│  ┌──────▼───────┐  │
│  │   Scorers    │  │  ← Pure functions, no I/O
│  └──────────────┘  │
└────────┬───────────┘
         │ asyncpg
         ▼
┌────────────────────┐
│    PostgreSQL 16   │
└────────────────────┘
```

---

## ADR-001: Flat Monolith Over Microservices

**Decision:** Single FastAPI application, single PostgreSQL database, no message brokers in Phase 1.

**Context:** LLM evaluation platforms at companies like Brainlid, Scale AI, and Weights & Biases typically start as monoliths and only distribute when operational load demands it. Premature decomposition into services (e.g., a separate "scorer service") adds network hops, distributed transaction complexity, and operational overhead without any benefit at Phase 1 scale.

**Consequences:**
- (+) Entire request lifecycle is one function call stack — easy to trace and debug
- (+) No serialization overhead between scoring and result persistence
- (+) Single deployment unit simplifies CI/CD and local development
- (-) Horizontal scaling requires careful state management (mitigated: all state is in PostgreSQL)
- (-) Long-running evaluations will block the event loop (mitigated in Phase 2 by background tasks)

**Review trigger:** When single-instance throughput saturates or scoring latency exceeds 30s p99.

---

## ADR-002: JSONB for Dataset Rows and Eval Results

**Decision:** Store `Dataset.rows`, `EvalRun.results`, and `EvalRun.metrics` as PostgreSQL JSONB columns rather than normalized relational tables.

**Context:** Evaluation schemas evolve rapidly in early product stages. A normalized `dataset_rows` table would require a migration for every new optional field (e.g., `metadata`, `tags`, `difficulty`). JSONB provides schema flexibility while retaining the ability to index specific keys when query patterns stabilize.

**Consequences:**
- (+) Schema changes to row format are non-breaking — old rows and new rows coexist
- (+) Entire dataset is retrievable in a single query without joins
- (+) PostgreSQL JSONB supports GIN indexes for key-level filtering when needed
- (-) Cannot enforce row-level schema constraints at the DB layer — validation is Pydantic's responsibility
- (-) Aggregation queries across rows require JSONB operators (`@>`, `#>>`) which are less readable than SQL

**Migration path:** When query patterns on result data are well-understood, individual JSONB fields can be promoted to columns via Alembic with zero data loss.

---

## ADR-003: UUID Primary Keys

**Decision:** Use `uuid.UUID` (v4) as the primary key type for all tables, stored as PostgreSQL `UUID`.

**Context:** Sequential integer IDs leak information (how many records exist, creation order) and complicate distributed scenarios (ID collisions on merge). UUID v4 is universally understood, generates without a DB roundtrip, and is the industry default for modern APIs.

**Consequences:**
- (+) IDs are safe to expose in URLs without information leakage
- (+) IDs can be generated client-side (useful for idempotent create patterns)
- (-) UUID v4 indexes are less cache-friendly than sequential integers at very high cardinality
- (-) UUIDs are slightly more verbose in URLs and logs

**Note:** UUID v7 (time-ordered) is a viable upgrade for better index locality — a one-migration change when warranted.

---

## ADR-004: Synchronous Scoring in Phase 1

**Decision:** Scoring executes synchronously within the HTTP request/response cycle. No background task queue.

**Context:** Phase 1 explicitly accepts model outputs from the caller (the platform does not call LLM APIs yet). Scoring itself is CPU-bound Python with no I/O — for datasets up to ~1000 rows, latency is under 100ms. Adding Celery, Redis, and worker infrastructure to solve a problem that doesn't yet exist violates YAGNI.

**Consequences:**
- (+) No operational dependencies beyond PostgreSQL
- (+) Request latency is fully synchronous and predictable
- (+) The entire evaluation lifecycle is testable with `AsyncClient` — no worker mocking
- (-) Large datasets (10k+ rows) will cause perceptible HTTP latency
- (-) When Phase 2 adds real LLM calls (network I/O, rate limits, retries), in-process execution becomes untenable

**Migration path:** `EvalRunService.create_and_execute_run` is already structured as a pure function that can be invoked by a background worker. Adding Celery in Phase 2 requires wrapping the service call, not rewriting it.

---

## ADR-005: Pydantic v2 Settings with Production Validators

**Decision:** Use `pydantic-settings` with a `model_validator` that raises on unsafe production configurations.

**Context:** The most common misconfiguration error in deployed services is running a debug build with default credentials in production. Rather than relying on runbooks or documentation, we encode the invariants directly in the settings class. If `ENVIRONMENT=production` and `DEBUG=true`, the application refuses to start.

**Consequences:**
- (+) Misconfiguration fails loudly at startup, not silently in production behavior
- (+) Settings validation is testable — the validator is a pure Pydantic method
- (-) Requires `ENVIRONMENT` to be set accurately — a stale `.env` can cause confusion

---

## ADR-006: Scorer Strategy Pattern via Dict Registry

**Decision:** Scorers are registered in a plain dict (`_REGISTRY`) in `scoring/registry.py`, not via Python entrypoints, metaclass magic, or plugin frameworks.

**Context:** Over-engineering the extension mechanism is a common trap in platform-style projects. A dict registry is:
- Immediately readable — the complete list of scorers is visible at a glance
- Trivially testable — `get_scorer("unknown")` raises a clean `ValueError`
- Zero-overhead at import time — no discovery scanning

**When to reconsider:** If EvalForge grows a plugin ecosystem where third parties install scorers via `pip install evalforge-scorer-xyz`, Python entrypoints become appropriate. That's a future problem.

---

## ADR-007: expire_on_commit=False on AsyncSession

**Decision:** The SQLAlchemy `async_sessionmaker` is configured with `expire_on_commit=False`.

**Context:** SQLAlchemy's default behavior expires all ORM attributes after `session.commit()`. In a synchronous context, accessing an expired attribute triggers an implicit lazy load. In an async context, implicit lazy loads raise `MissingGreenlet` because there is no event loop to drive them. Since FastAPI routes frequently access model attributes after the session commits (e.g., to serialize a response), `expire_on_commit=False` prevents this class of runtime error.

**Tradeoff:** ORM objects may hold stale data if the database is modified between a commit and subsequent attribute access in the same request. For EvalForge's single-writer, request-scoped session model, this is not a risk.

---

## ADR-008: Test Isolation via Transaction Rollback

**Decision:** Integration tests run inside a database transaction that is rolled back after each test, rather than truncating tables between tests.

**Context:** Table truncation requires either a superuser or careful ordering of truncations to respect foreign key constraints. It is also significantly slower than rollback. The rollback approach is standard for SQLAlchemy async test patterns and provides complete isolation with no cleanup code in test functions.

**Consequence:** Tests must not call `session.commit()` directly. The test session's `commit()` is a no-op at the transport level because the outer transaction is never committed. This is by design.

---

## Layer Boundary Rules

These rules are enforced by code review and the architecture consistency check in CI:

| Layer         | Can call            | Cannot call                     |
|---------------|---------------------|---------------------------------|
| `api/`        | `services/`         | `db/session`, `models/`, `scoring/` directly |
| `services/`   | `db/session`, `models/`, `scoring/` | `api/` |
| `scoring/`    | `schemas/`          | `db/`, `services/`, `api/`      |
| `models/`     | `db/base`           | Everything else                 |
| `schemas/`    | Nothing             | Everything else                 |
| `core/`       | Nothing             | Domain modules                  |

---

## Future Architecture: Phase 2 Sketch

When Phase 2 ships LLM provider integration and background execution:

```
Client
  │
  ▼ POST /api/v1/runs/
FastAPI
  │ Creates EvalRun(status=PENDING)
  │ Enqueues task
  ▼
Celery Worker ◄── Redis (broker)
  │ Calls LLM provider (OpenAI / Anthropic / Bedrock)
  │ Runs scorer
  │ Persists results
  ▼
PostgreSQL

Client ◄── GET /api/v1/runs/{id}  (polls for COMPLETED)
```

The service layer is already structured to support this transition without rewriting business logic.
