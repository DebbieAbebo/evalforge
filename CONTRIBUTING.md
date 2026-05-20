# Contributing to EvalForge

Thank you for your interest in contributing. This document covers the development workflow, code standards, and review process.

## Table of Contents

- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Code Standards](#code-standards)
- [Testing Requirements](#testing-requirements)
- [Commit Conventions](#commit-conventions)
- [Pull Request Process](#pull-request-process)
- [Adding a New Scorer](#adding-a-new-scorer)

---

## Development Setup

**Requirements:** Python 3.12+, Docker, Make

```bash
# 1. Fork and clone the repository
git clone https://github.com/yourusername/evalforge.git
cd evalforge

# 2. Install all dependencies (includes dev tools)
make install-dev

# 3. Start infrastructure
docker compose up -d postgres
make migrate

# 4. Copy and configure environment
cp .env.example .env

# 5. Start the dev server
make dev

# 6. Verify everything works
make test-unit
```

---

## Project Structure

The codebase follows a strict layered architecture. Understanding which layer owns what is critical before contributing.

```
app/
├── api/v1/endpoints/   ← HTTP routing only. No business logic. No direct DB access.
├── services/           ← All business logic lives here. Calls DB, calls scoring engine.
├── scoring/            ← Pure functions. No I/O, no async. Easily unit-tested.
├── models/             ← SQLAlchemy ORM models. No methods beyond __repr__.
├── schemas/            ← Pydantic v2 schemas for request/response validation.
├── db/                 ← Engine, session factory, base class. No queries here.
└── core/               ← Settings, logging. No domain knowledge.
```

**The rule:** data flows `routes → services → db`. Scorers are called by services. Schemas cross all layers but are never mutated outside their own module.

---

## Code Standards

### Type Hints

All functions must have full type annotations. The codebase runs `mypy --strict`. PRs that reduce type coverage will not be merged.

```python
# ✓ Correct
async def get_dataset(db: AsyncSession, dataset_id: uuid.UUID) -> Dataset:
    ...

# ✗ Wrong — missing return type, untyped arg
async def get_dataset(db, dataset_id):
    ...
```

### Async Patterns

- All database interactions must be `async` — never use sync SQLAlchemy drivers in request paths
- Do not use `await` inside list comprehensions — assign to a variable first
- Prefer `async with session:` over manual `session.close()` calls

### Error Handling

- Raise domain-specific exceptions from services (`DatasetNotFoundError`, not `ValueError`)
- Routes catch domain exceptions and map them to HTTP responses
- Never let raw SQLAlchemy exceptions propagate to the HTTP layer

### Logging

Use `structlog` throughout. Every significant operation should log at the appropriate level with structured key-value context:

```python
logger.info("eval_run.completed", run_id=str(run.id), pass_rate=metrics.pass_rate)
```

Do not use f-string interpolation in log messages — it defeats structured logging.

---

## Testing Requirements

Every PR must:

1. **Maintain or improve** the overall test coverage percentage
2. Include **unit tests** for any new pure-function logic (scorers, validators)
3. Include **integration tests** for any new API endpoints or service methods
4. Pass `make check` (lint + typecheck) with zero issues

### Test Database

Integration tests require a running PostgreSQL instance. The CI workflow spins one up automatically. Locally:

```bash
# Start isolated test DB (port 5433)
make docker-test-up

# Run integration tests against it
DB_PORT=5433 DB_NAME=evalforge_test make test-integration
```

Tests use transaction rollback for isolation — no truncation between tests. Do not commit inside test functions.

---

## Commit Conventions

We use [Conventional Commits](https://www.conventionalcommits.org/). All commit messages must follow this format:

```
<type>(<scope>): <description>

[optional body]

[optional footer]
```

**Types:**

| Type       | When to use                                      |
|------------|--------------------------------------------------|
| `feat`     | A new feature or capability                      |
| `fix`      | A bug fix                                        |
| `refactor` | Code change that is not a fix or feature         |
| `test`     | Adding or updating tests                         |
| `docs`     | Documentation only changes                       |
| `chore`    | Build process, dependency updates, tooling       |
| `perf`     | Performance improvement                          |
| `ci`       | Changes to CI/CD configuration                  |

**Scopes:** `api`, `scoring`, `db`, `models`, `schemas`, `services`, `docker`, `deps`, `tests`

**Examples:**

```
feat(scoring): add semantic similarity scorer using sentence-transformers
fix(api): return 422 instead of 500 when actual_outputs count mismatches dataset
refactor(services): extract run execution into standalone function for testability
test(scoring): add edge case tests for unicode normalization in exact_match
docs(api): add example curl commands to dataset endpoint docstrings
chore(deps): bump fastapi from 0.115.4 to 0.115.5
```

---

## Pull Request Process

1. **Open an issue first** for non-trivial changes to align on approach
2. Branch from `main` using the naming convention: `feat/scorer-semantic`, `fix/pagination-off-by-one`
3. Keep PRs focused — one logical change per PR
4. Fill in the PR template completely
5. Ensure CI passes before requesting review
6. Squash commits before merge if the branch has more than 3 commits

---

## Adding a New Scorer

EvalForge is designed to make adding scorers straightforward. Here is the full process:

### 1. Implement the scorer

Create `app/scoring/your_scorer.py`:

```python
from app.scoring.exact_match import ScorerInput
from app.schemas.eval_run import RowResult, RunMetrics

def score_your_method(item: ScorerInput) -> RowResult:
    # Pure function — no I/O, no async
    score = ...  # float between 0.0 and 1.0
    return RowResult(
        input=item.input,
        expected_output=item.expected_output,
        actual_output=item.actual_output,
        score=score,
        passed=score >= 0.5,
    )

def run_your_scorer(items: list[ScorerInput]) -> tuple[list[RowResult], RunMetrics]:
    from app.scoring.exact_match import compute_metrics
    results = [score_your_method(i) for i in items]
    return results, compute_metrics(results)
```

### 2. Register the scorer

In `app/scoring/registry.py`:

```python
from app.scoring.your_scorer import run_your_scorer

_REGISTRY: dict[str, ScorerFn] = {
    "exact_match": run_exact_match_scorer,
    "your_scorer": run_your_scorer,  # Add this line
}
```

### 3. Update the schema

In `app/schemas/eval_run.py`, expand the `scorer` Literal:

```python
scorer: Literal["exact_match", "your_scorer"] = "exact_match"
```

### 4. Write tests

Add `tests/unit/test_scoring/test_your_scorer.py` with full coverage of your scoring logic. The scorer must be testable without any infrastructure.

### 5. Open a PR

That's it. The scorer is now available in the API automatically.

---

## Questions

Open a GitHub Discussion for questions. Do not open issues for questions — reserve issues for confirmed bugs and tracked feature requests.
