# EvalForge — Recruiter & Hiring Manager Summary

> This document is for your reference — do not include in the public repository.
> Use the bullet points below for your resume, LinkedIn, and interview prep.

---

## What This Project Demonstrates

### Advanced Python Backend Engineering

- Python 3.12 with strict `mypy` type checking across the entire codebase
- Async-native architecture using `asyncio`, `asyncpg`, and SQLAlchemy 2.0 async
- Pydantic v2 for schema validation, serialization, and settings management
- Clean layered architecture: routes → services → scoring engine, with explicit dependency flow
- Domain-driven error handling: typed domain exceptions at the service layer, HTTP mapping at the route layer

### FastAPI Expertise

- Application factory pattern (`create_app()`) with async lifespan management
- FastAPI dependency injection for database sessions (`Depends(get_db_session)`)
- Response model typing with Pydantic v2 `from_attributes` ORM mode
- Annotated dependency aliases for ergonomic function signatures
- ORJSON response class for high-performance JSON serialization

### Database Engineering

- SQLAlchemy 2.0 async with `async_sessionmaker` and `AsyncSession`
- Per-request session lifecycle with automatic commit/rollback
- UUID v4 primary keys — no sequential ID leakage
- JSONB storage for flexible schema evolution without migrations
- Alembic migrations with separate sync/async URL configuration
- `expire_on_commit=False` to prevent `MissingGreenlet` in async contexts
- `NullPool` engine for test isolation — no connection sharing between tests

### Testing Discipline

- Unit tests for all scoring logic — zero infrastructure dependencies
- Integration tests against real PostgreSQL using transaction rollback isolation
- FastAPI `AsyncClient` with dependency override for full-stack testing without network
- Coverage reporting configured in CI with Codecov integration
- Pytest configured with `asyncio_mode="auto"` for async test support

### Infrastructure & DevOps

- Multi-stage Dockerfile: builder stage for deps, minimal runtime stage
- Non-root container user for security
- Docker HEALTHCHECK with curl probe
- Docker Compose with service health conditions (`service_healthy`) for dependency ordering
- Separate `postgres_test` profile to isolate test data from dev data
- GitHub Actions CI with parallel lint/test/docker jobs and GHA layer cache

### API Design

- RESTful resource naming with versioning (`/api/v1/`)
- Consistent pagination schema across all list endpoints
- Structured error responses with machine-readable `code` field
- Health endpoint returning environment, version, and DB connectivity
- Scorer registry pattern enabling new scoring strategies without API changes

---

## Resume Bullet Points

Choose 3–5 that best fit the role you're applying for:

**For AI Tooling / LLM Evaluation Roles:**
- Designed and built EvalForge, a self-hosted LLM evaluation platform with a pluggable scoring engine (exact-match in Phase 1; semantic similarity and LLM-as-judge in roadmap), persistent run history, and per-row regression tracking via REST API
- Implemented an extensible scorer registry pattern enabling new evaluation strategies to be added without API or database changes; new scorers require one dict entry and a test file
- Architected JSONB-backed dataset and result storage in PostgreSQL, enabling flexible schema evolution without blocking migrations as evaluation formats expand

**For Backend Engineering Roles:**
- Built a production-ready FastAPI service with full async SQLAlchemy 2.0 integration, Pydantic v2 validation, Alembic migrations, structlog structured logging, and a multi-stage Docker build targeting a non-root runtime image
- Enforced strict layer boundaries (routes → services → data layer) with no business logic in route handlers; domain exceptions bubble up from services and are mapped to HTTP responses at the API boundary
- Achieved test isolation via per-test transaction rollback on a real PostgreSQL instance, eliminating truncation overhead while ensuring each test starts with a clean state

**For Platform Engineering Roles:**
- Configured GitHub Actions CI pipeline with parallel lint (ruff), type checking (mypy --strict), integration tests against a Dockerized PostgreSQL service, and a Buildx-cached Docker image build — all jobs must pass before merge
- Designed Pydantic v2 settings with a `model_validator` that enforces production invariants at startup: rejects `DEBUG=true` and default credentials in the `production` environment
- Documented 8 architectural decision records (ADRs) covering JSONB storage rationale, UUID key selection, synchronous vs. async scoring tradeoffs, and test isolation strategy

**For Full-Stack / Generalist Roles:**
- Built and documented a complete backend platform from scratch: project structure, Docker Compose local environment, database migrations, REST API, test suite, CI/CD pipeline, and deployment guides for Render and Railway

---

## GitHub Repository Description

```
Self-hosted LLM evaluation and regression testing platform. Upload evaluation datasets, score model outputs via REST API, and track accuracy regressions across model versions. Built with FastAPI, async SQLAlchemy 2.0, PostgreSQL, Pydantic v2, and Docker.
```
(280 characters — fits GitHub's description field)

---

## GitHub Topics / Tags

```
fastapi  python  llm  llm-evaluation  machine-learning  nlp  evaluation  
regression-testing  postgresql  sqlalchemy  pydantic  docker  asyncio  
rest-api  backend  platform-engineering  ai-tooling
```

---

## Interview Discussion Points

These topics will come up in technical interviews. Prepare answers for each:

1. **"Why JSONB instead of a normalized rows table?"**
   Evaluation schemas are unstable early in a product's life. JSONB lets the schema evolve per-dataset without blocking migrations. PostgreSQL's JSONB supports GIN indexing when query patterns stabilize. The migration to a normalized table is straightforward if needed.

2. **"How does your test isolation work?"**
   Each integration test runs inside a SQLAlchemy `AsyncSession` that's bound to a database connection where the outer transaction is never committed. The session is rolled back after the test. No truncation, no `DROP TABLE`, no test ordering dependencies.

3. **"Why is scoring synchronous in Phase 1?"**
   The caller submits model outputs directly — no network I/O in the scoring path. For datasets up to ~1000 rows, in-process scoring completes in under 100ms. Adding a task queue (Celery/Redis) to solve a non-problem adds operational complexity. The service layer is already structured to be invoked by a background worker with no rewriting required.

4. **"How would you add a new scorer?"**
   One file in `app/scoring/`, one dict entry in `scoring/registry.py`, one Literal addition in `schemas/eval_run.py`, and a unit test file. No framework magic, no discovery scanning — the registry is a plain dict that's readable in 10 lines.

5. **"What would you change for 10x scale?"**
   Connection pool tuning (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`), read replica for list queries, horizontal API scaling (stateless app layer), and — most importantly — moving to async LLM calls in background workers once Phase 2 ships real provider integration. JSONB columns may warrant GIN indexes as row volume grows.
