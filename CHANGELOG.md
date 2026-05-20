# Changelog

All notable changes to EvalForge are documented here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
Versioning follows [Semantic Versioning](https://semver.org/).

---

## [Unreleased]

### Planned (Phase 2)
- Provider adapters for OpenAI, Anthropic, and AWS Bedrock
- Background task execution for long-running evaluations
- Semantic similarity scorer using sentence-transformers
- LLM-as-judge scorer with configurable rubrics
- Run comparison endpoint (`/api/v1/runs/{a}/diff/{b}`)
- Dataset versioning with immutable history

---

## [0.1.0] — 2025-01-01

### Phase 1 MVP — Initial Release

#### Added
- **FastAPI application** with async lifespan management and structured JSON logging via `structlog`
- **Dataset API** (`POST /api/v1/datasets/`, `GET /api/v1/datasets/`, `GET /api/v1/datasets/{id}`)
  - Accepts structured prompt/expected-output pairs as JSONB
  - Full Pydantic v2 validation with field-level error reporting
  - Paginated list endpoint
- **Eval Run API** (`POST /api/v1/runs/`, `GET /api/v1/runs/`, `GET /api/v1/runs/{id}`)
  - Synchronous evaluation execution in Phase 1
  - Per-row result storage with pass/fail status
  - Aggregate metrics: total, passed, failed, pass_rate, mean_score
  - Dataset filter on list endpoint
- **Exact-match scorer** with whitespace and case normalization
- **Scorer registry** — extensible strategy pattern for adding new scorers without API changes
- **Alembic migration** for initial schema (`datasets`, `eval_runs` tables with JSONB columns and indexes)
- **Async SQLAlchemy 2.0** with per-request session management and automatic rollback on error
- **Pydantic v2 settings** with environment-specific validation (blocks `DEBUG=true` in production)
- **PostgreSQL 16** with JSONB for flexible row/result storage
- **Health endpoint** (`GET /api/v1/health`) with live DB connectivity check
- **Docker Compose** with separate dev and test database services
- **Multi-stage Dockerfile** with non-root user and health check
- **Pytest suite** with 12 unit tests (scoring) and full integration test coverage of all endpoints
- **GitHub Actions CI** with lint, type check, test, and Docker build jobs
- **Makefile** with ergonomic developer targets
- **Dev seed script** with realistic geography and arithmetic datasets

#### Architecture decisions recorded in `ARCHITECTURE.md`

[Unreleased]: https://github.com/yourusername/evalforge/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/yourusername/evalforge/releases/tag/v0.1.0
