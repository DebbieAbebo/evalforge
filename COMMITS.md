# Conventional Commit History

This documents the recommended Git commit sequence for building EvalForge incrementally.
Each commit leaves the repository in a clean, runnable state.
Use these as your actual commit messages — they signal engineering maturity to reviewers.

---

## Phase 1 — MVP Build Sequence

```
chore: initialize project with pyproject.toml and hatchling build system

Sets up Python 3.12 project with fastapi, sqlalchemy 2.0 async, pydantic v2,
alembic, structlog, pytest, and ruff. Includes dev extras and mypy strict config.
```

```
chore: add Docker and Docker Compose configuration

Multi-stage Dockerfile with builder and runtime stages, non-root user,
and HEALTHCHECK. Compose file includes dev API service, postgres with
healthcheck, and isolated postgres_test for test isolation.
```

```
feat(core): add Pydantic v2 settings with environment validation

Settings loaded from environment variables and .env file via pydantic-settings.
Computed fields for async/sync database URLs. Production validator blocks
DEBUG=true and weak passwords at startup rather than silently misbehaving.
```

```
feat(core): configure structlog with JSON production renderer

JSON output in production/staging, rich console renderer in development/test.
App context (name, version, environment) injected into every log line.
Noisy library loggers suppressed.
```

```
feat(db): add async SQLAlchemy engine with per-request session management

NullPool engine for tests. Session factory with expire_on_commit=False
to prevent MissingGreenlet errors on attribute access post-commit.
FastAPI dependency yields session with automatic commit/rollback.
```

```
feat(db): add declarative base with UUID and timestamp mixins

UUIDMixin provides uuid4 primary key. TimestampMixin provides
server-generated created_at/updated_at. Applied to all domain models.
```

```
feat(models): add Dataset ORM model with JSONB row storage

Stores prompt/expected-output pairs as JSONB for schema flexibility.
row_count denormalized for O(1) count queries. Relationship to EvalRun
configured with lazy=noload to prevent implicit async loads.
```

```
feat(models): add EvalRun ORM model with RunStatus enum

Captures model_id, scorer, status lifecycle, per-row JSONB results,
aggregate JSONB metrics, and error state. ForeignKey to datasets
with CASCADE delete. StrEnum for status values.
```

```
feat(schemas): add Pydantic v2 schemas for datasets and eval runs

DatasetCreate validates row list is non-empty and names are stripped.
DatasetRow enforces non-empty input and expected_output. EvalRunCreate
uses Literal type for scorer to restrict to registered values.
RunMetrics schema with bounded float fields for pass_rate/mean_score.
```

```
feat(scoring): implement exact-match scorer as pure functions

score_exact_match normalizes whitespace and casing before comparison.
compute_metrics aggregates per-row results into RunMetrics. All functions
are synchronous with no I/O — independently testable without infrastructure.
ScorerRegistry uses dict pattern for transparent, readable extension.
```

```
feat(services): add DatasetService with create, get, and paginated list

Business logic fully separated from route layer. DatasetNotFoundError
is a domain exception caught at the route boundary. JSONB serialization
via Pydantic model_dump() before persistence.
```

```
feat(services): add EvalRunService with scoring orchestration

create_and_execute_run validates output count matches dataset row count,
dispatches to scorer registry, persists per-row results and aggregate
metrics, handles failure state. Structured logging at each lifecycle stage.
```

```
feat(services): add HealthService for DB connectivity probe

Isolates the SELECT 1 ping from the route layer. Returns bool result
so the route can construct the HealthResponse without knowing DB details.
```

```
feat(api): add /api/v1/datasets endpoints

POST /datasets/ → 201 with DatasetRead
GET  /datasets/ → paginated DatasetListResponse
GET  /datasets/{id} → DatasetReadWithRows (includes full row data)
Domain exceptions mapped to 404 with structured error body.
```

```
feat(api): add /api/v1/runs endpoints

POST /runs/ → 201 with EvalRunRead (metrics, status, timing)
GET  /runs/ → paginated list with optional dataset_id filter
GET  /runs/{id} → EvalRunReadWithResults (per-row result detail)
```

```
feat(api): add /api/v1/health liveness endpoint

Returns status, version, environment, and db_connected.
Useful for load balancer health checks and deployment readiness probes.
```

```
feat(db): add Alembic configuration and initial schema migration

alembic.ini configured for UTC timestamps and descriptive filenames.
env.py imports all models for autogenerate detection. Initial migration
creates datasets and eval_runs with JSONB columns and targeted indexes.
Uses sync psycopg2 driver (Alembic requirement) while app uses asyncpg.
```

```
test: add pytest fixtures with transaction-rollback test isolation

conftest.py provides session-scoped test engine with full schema creation,
per-test AsyncSession inside a rolled-back transaction, and AsyncClient
with app dependency override for db_session injection. No truncation needed.
```

```
test(scoring): add comprehensive unit tests for exact-match scorer

Tests cover: match, mismatch, case insensitivity, whitespace normalization,
trailing newline normalization, empty strings, metric aggregation (all-pass,
all-fail, mixed), and end-to-end scorer invocation.
12 tests, 100% coverage of scoring module.
```

```
test(api): add integration tests for datasets and eval runs endpoints

Integration tests cover: create, retrieve, list with pagination, 404 handling,
422 validation, perfect/partial/wrong-count eval runs, run history filtering.
All tests run against real PostgreSQL with transaction rollback isolation.
```

```
ci: add GitHub Actions workflow with lint, typecheck, test, and docker build

Lint job: ruff check + format check.
Test job: spins up postgres:16-alpine, runs full pytest suite with coverage upload.
Docker job: builds production image with Buildx cache.
Matrix is Python 3.12 with room to expand.
```

```
docs: add README, ARCHITECTURE, CONTRIBUTING, CHANGELOG, DEPLOYMENT guides

README includes architecture diagram, quickstart for Docker and local,
full API reference with curl examples, and roadmap.
ARCHITECTURE.md captures 8 ADRs with context, decision, and consequences.
DEPLOYMENT.md covers Render and Railway with render.yaml IaC.
```

```
chore: add Makefile with ergonomic developer targets

Targets: install-dev, dev, migrate, test, test-unit, test-integration,
test-cov, lint, format, typecheck, check, docker-up, docker-down,
docker-test-up, clean, clean-db, seed-db.
Color-coded help output via make help.
```

```
chore: add dev seed script with realistic geography and math datasets

Inserts two datasets (8-row geography, 5-row arithmetic) and two eval runs
with realistic model outputs including one incorrect answer per dataset.
Invocable via make seed-db or python scripts/seed_dev_data.py.
```
