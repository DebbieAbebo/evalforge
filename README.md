<div align="center">

## API Documentation

![Swagger UI](screenshots/swagger-ui.png)

# EvalForge

**Self-hosted LLM evaluation and regression testing platform**

[![CI](https://github.com/yourusername/evalforge/actions/workflows/ci.yml/badge.svg)](https://github.com/yourusername/evalforge/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/yourusername/evalforge/branch/main/graph/badge.svg)](https://codecov.io/gh/yourusername/evalforge)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Upload evaluation datasets → run scored evaluations → track accuracy across model versions.

[Quickstart](#quickstart) · [API Reference](#api-reference) · [Architecture](#architecture) · [Contributing](CONTRIBUTING.md)

</div>

---

## Why EvalForge?

AI teams shipping LLM-powered features face a persistent problem: **there is no reliable way to know if a model change made things better or worse without running the same evaluations repeatedly and comparing results over time.**

EvalForge gives you the infrastructure to:

- **Version your evaluation datasets** — structured prompt/expected-output pairs with schema validation
- **Run evaluations programmatically** — submit model outputs via REST API, get accuracy metrics back instantly
- **Track regression over time** — every run is persisted with per-row results and aggregate metrics, queryable by dataset and model ID
- **Own your data** — self-hosted, no external service dependency, no data leaving your infrastructure

Phase 1 ships exact-match scoring. Phase 2 adds semantic similarity, LLM-as-judge, and real LLM provider integration. See the [roadmap](#roadmap).

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         FastAPI 0.115                           │
│                                                                 │
│   POST /api/v1/datasets/   ──►  DatasetService                  │
│   POST /api/v1/runs/       ──►  EvalRunService                  │
│   GET  /api/v1/runs/       ──►  EvalRunService                  │
│   GET  /api/v1/health      ──►  HealthService                   │
│                                      │                          │
│                              ScoringRegistry                    │
│                            ┌──────────┴──────────┐             │
│                        exact_match         (+ Phase 2)          │
│                     (pure functions,                            │
│                      no I/O, 100% tested)                       │
└──────────────────────────────┬──────────────────────────────────┘
                               │  asyncpg / SQLAlchemy 2.0 async
                    ┌──────────▼──────────┐
                    │    PostgreSQL 16     │
                    │                     │
                    │  ┌───────────────┐  │
                    │  │   datasets    │  │  ← JSONB rows
                    │  ├───────────────┤  │
                    │  │   eval_runs   │  │  ← JSONB results + metrics
                    │  └───────────────┘  │
                    └─────────────────────┘
```

**Stack:** Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2.0 async · Alembic · PostgreSQL 16 · asyncpg · structlog · Pytest · Docker

**Design principles:**
- Routes contain zero business logic — all logic lives in services
- Scorers are pure functions with no I/O — independently unit-testable
- Domain exceptions bubble up from services; routes map them to HTTP responses
- Settings validation enforces production guards at startup

Full architectural decision records are in [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Project Structure

```
evalforge/
├── app/
│   ├── api/v1/
│   │   ├── endpoints/
│   │   │   ├── datasets.py        # Dataset CRUD — routing only
│   │   │   ├── eval_runs.py       # Eval run submission and history
│   │   │   └── health.py          # Liveness + DB connectivity check
│   │   └── router.py              # Route aggregation
│   ├── core/
│   │   ├── settings.py            # Pydantic v2 settings with prod validators
│   │   └── logging.py             # structlog — JSON in prod, rich console in dev
│   ├── db/
│   │   ├── base.py                # DeclarativeBase, UUIDMixin, TimestampMixin
│   │   └── session.py             # Async engine, session factory, FastAPI DI dep
│   ├── models/
│   │   ├── dataset.py             # Dataset ORM model
│   │   └── eval_run.py            # EvalRun ORM model + RunStatus enum
│   ├── schemas/
│   │   ├── dataset.py             # DatasetCreate, DatasetRead, DatasetRow
│   │   ├── eval_run.py            # EvalRunCreate, EvalRunRead, RunMetrics
│   │   └── common.py              # HealthResponse, ErrorResponse
│   ├── scoring/
│   │   ├── exact_match.py         # Exact-match scorer — pure functions, no I/O
│   │   └── registry.py            # Scorer strategy registry
│   ├── services/
│   │   ├── dataset_service.py     # Dataset business logic and DB operations
│   │   ├── eval_run_service.py    # Run orchestration, scoring dispatch
│   │   └── health_service.py      # DB connectivity probe
│   └── main.py                    # App factory, lifespan, exception handlers
├── alembic/
│   └── versions/001_initial.py    # Initial schema migration
├── tests/
│   ├── conftest.py                # Fixtures, test engine, transaction rollback
│   ├── integration/               # Full-stack API tests (requires DB)
│   │   ├── test_datasets_api.py
│   │   └── test_eval_runs_api.py
│   └── unit/
│       └── test_scoring/          # Pure scoring logic tests (no DB)
│           └── test_exact_match.py
├── scripts/
│   └── seed_dev_data.py           # Dev environment seed data
├── .github/workflows/ci.yml       # CI: lint → typecheck → test → docker build
├── docker-compose.yml             # Dev + test DB services
├── Dockerfile                     # Multi-stage, non-root, health check
├── Makefile                       # Ergonomic developer targets
├── ARCHITECTURE.md                # Architectural decision records (ADRs)
└── pyproject.toml                 # Hatchling build, deps, ruff, mypy, pytest config
```

---

## Quickstart

### Option A — Docker (recommended)

```bash
git clone https://github.com/yourusername/evalforge.git
cd evalforge

# Start PostgreSQL, run migrations, start API
docker compose up -d postgres
docker compose run --rm migrate
docker compose up api
```

API is live at `http://localhost:8000`
Interactive docs at `http://localhost:8000/docs`

### Option B — Local (Python 3.12+)

```bash
git clone https://github.com/yourusername/evalforge.git
cd evalforge

make install-dev          # pip install -e ".[dev]" psycopg2-binary
cp .env.example .env      # edit DB credentials if needed

docker compose up -d postgres   # or use an existing Postgres instance
make migrate                    # alembic upgrade head
make dev                        # uvicorn with hot reload
```

### Load example data

```bash
make seed-db    # inserts geography + math datasets with example eval runs
```

---

## API Reference

Full interactive documentation is available at `/docs` (Swagger UI) and `/redoc` (ReDoc).

### Upload a dataset

```bash
curl -s -X POST http://localhost:8000/api/v1/datasets/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "geography-capitals-v1",
    "description": "Country → capital city Q&A",
    "rows": [
      {"input": "Capital of France?",    "expected_output": "Paris"},
      {"input": "Capital of Germany?",   "expected_output": "Berlin"},
      {"input": "Capital of Japan?",     "expected_output": "Tokyo"}
    ]
  }' | jq .
```

```json
{
  "id": "3f2a1b4c-...",
  "name": "geography-capitals-v1",
  "row_count": 3,
  "schema_version": 1,
  "created_at": "2025-01-01T12:00:00Z"
}
```

### Submit an evaluation run

```bash
curl -s -X POST http://localhost:8000/api/v1/runs/ \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_id": "3f2a1b4c-...",
    "model_id": "gpt-4o-mini",
    "scorer": "exact_match",
    "actual_outputs": ["Paris", "Berlin", "Osaka"]
  }' | jq .
```

```json
{
  "id": "9a8b7c6d-...",
  "dataset_id": "3f2a1b4c-...",
  "model_id": "gpt-4o-mini",
  "scorer": "exact_match",
  "status": "completed",
  "metrics": {
    "total": 3,
    "passed": 2,
    "failed": 1,
    "pass_rate": 0.6667,
    "mean_score": 0.6667
  },
  "started_at": "2025-01-01T12:00:01Z",
  "completed_at": "2025-01-01T12:00:01Z"
}
```

### Fetch per-row results

```bash
curl -s http://localhost:8000/api/v1/runs/9a8b7c6d-... | jq '.results'
```

```json
[
  {"input": "Capital of France?",  "expected_output": "Paris",  "actual_output": "Paris",  "score": 1.0, "passed": true},
  {"input": "Capital of Germany?", "expected_output": "Berlin", "actual_output": "Berlin", "score": 1.0, "passed": true},
  {"input": "Capital of Japan?",   "expected_output": "Tokyo",  "actual_output": "Osaka",  "score": 0.0, "passed": false}
]
```

### List run history for a dataset

```bash
curl -s "http://localhost:8000/api/v1/runs/?dataset_id=3f2a1b4c-...&page=1&page_size=20" | jq .
```

### Health check

```bash
curl -s http://localhost:8000/api/v1/health | jq .
```

```json
{
  "status": "ok",
  "version": "0.1.0",
  "environment": "development",
  "db_connected": true
}
```

---

## Development

```bash
make help            # list all available targets

make test            # full test suite with coverage (requires DB)
make test-unit       # unit tests only — no infrastructure required
make test-integration

make lint            # ruff check + format check
make format          # auto-fix with ruff
make typecheck       # mypy --strict
make check           # lint + typecheck together

make migrate                          # apply pending migrations
make migrate-new MSG="add scorer foo" # generate autogenerated migration
make migrate-history                  # show migration timeline
```

### Running integration tests locally

```bash
make docker-test-up   # starts postgres_test on port 5433

DB_PORT=5433 DB_NAME=evalforge_test pytest tests/integration/ -v
```

---

## Roadmap

### Phase 2 — LLM Provider Integration
- **Provider adapters:** OpenAI, Anthropic, AWS Bedrock via a unified `ModelAdapter` interface
- **Async run execution:** Background task dispatch so evaluations don't block HTTP requests
- **Semantic similarity scorer:** Cosine similarity via `sentence-transformers` for non-exact match use cases
- **LLM-as-judge scorer:** GPT-4 or Claude rates outputs on a configurable rubric — no expected outputs needed

### Phase 3 — Regression Analysis
- **Run diff endpoint:** `GET /api/v1/runs/{a}/diff/{b}` — which rows flipped pass→fail or fail→pass
- **Threshold alerts:** Webhook notification when pass_rate drops below a configurable floor
- **Dataset versioning:** Immutable dataset snapshots so historical runs remain reproducible

### Phase 4 — Observability & Scale
- **Prometheus metrics:** Request latency, run throughput, scorer timing
- **Redis result caching:** Cache aggregate metrics for hot datasets
- **Batch evaluation API:** Submit multiple model variants in a single request for parallel evaluation

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, code standards, and instructions for adding a new scorer.

---

## License

MIT — see [LICENSE](LICENSE) for details.
