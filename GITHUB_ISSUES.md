# Suggested GitHub Issues

These are realistic, well-scoped issues that demonstrate professional project management
and create a compelling contribution surface for open source engagement.

Copy each to your GitHub Issues tracker as appropriate.

---

## Phase 2 — Feature Issues

---

### Issue #1: Add OpenAI provider adapter for automated model evaluation

**Labels:** `enhancement`, `phase-2`, `good-first-issue`

**Description:**

Currently, callers must supply `actual_outputs` directly in the eval run request.
This works for replay-based evaluation but requires the caller to handle LLM API calls themselves.

Phase 2 should let EvalForge call the model directly, given an API key and model ID.

**Acceptance criteria:**
- [ ] `ProviderAdapter` abstract base class defined in `app/providers/base.py`
- [ ] `OpenAIAdapter` implemented in `app/providers/openai.py` using `httpx` (not the OpenAI SDK, to keep dependencies minimal)
- [ ] `actual_outputs` becomes optional in `EvalRunCreate` — if omitted, the platform calls the model
- [ ] API key stored in settings, not hardcoded
- [ ] Provider call errors surface as `EvalRun.status = failed` with `error_message` set
- [ ] Unit tests mock the HTTP call (no live API required in CI)

**Implementation notes:**
- Use `httpx.AsyncClient` with a timeout — LLM calls must not hang indefinitely
- Implement retry logic with exponential backoff for 429/503 responses
- The adapter receives `List[str]` of prompts and returns `List[str]` of completions

---

### Issue #2: Semantic similarity scorer using sentence-transformers

**Labels:** `enhancement`, `phase-2`, `scorer`

**Description:**

Exact-match scoring fails on semantically correct answers with different phrasing.
Example: expected `"Paris"`, actual `"The capital is Paris."` — exact match fails, but the answer is correct.

Add a semantic similarity scorer that embeds both strings and returns cosine similarity.

**Acceptance criteria:**
- [ ] `app/scoring/semantic_similarity.py` implemented as pure functions
- [ ] Uses `sentence-transformers` with a configurable model (default: `all-MiniLM-L6-v2`)
- [ ] Threshold for `passed=True` is configurable per-run (default: 0.85)
- [ ] Scorer is registered in `scoring/registry.py`
- [ ] `scorer` field in `EvalRunCreate` extended to include `"semantic_similarity"`
- [ ] Unit tests use fixed embeddings to avoid model download in CI
- [ ] Performance note: embedding is batched, not per-row, to minimize inference time

**Design consideration:**
The model download (~90MB) should happen at startup or on first use, not per-request.
Consider a module-level singleton for the embedding model.

---

### Issue #3: Run diff endpoint — detect per-row regressions between runs

**Labels:** `enhancement`, `phase-2`

**Description:**

Teams need to know which specific rows regressed (pass→fail) or recovered (fail→pass) between two runs.
A flat pass_rate comparison is insufficient for diagnosing what broke.

**Proposed endpoint:**
```
GET /api/v1/runs/{run_a_id}/diff/{run_b_id}
```

**Response schema:**
```json
{
  "run_a_id": "...",
  "run_b_id": "...",
  "pass_rate_delta": -0.08,
  "regressions": [
    {"input": "...", "expected": "...", "run_a_output": "Paris", "run_b_output": "Lyon"}
  ],
  "recoveries": [...],
  "unchanged_pass": 42,
  "unchanged_fail": 3
}
```

**Acceptance criteria:**
- [ ] Both runs must reference the same dataset — return 422 if not
- [ ] Response categorizes each row as: regression, recovery, unchanged_pass, unchanged_fail
- [ ] New `RunDiffService` in `app/services/run_diff_service.py`
- [ ] Integration tests cover all four row categories

---

### Issue #4: LLM-as-judge scorer

**Labels:** `enhancement`, `phase-2`, `scorer`

**Description:**

Some outputs cannot be evaluated by string matching or embedding similarity.
Creative, explanatory, or multi-part answers require a rubric-based judge.

Add a scorer that sends the `(input, expected_output, actual_output)` triple to an LLM
with a configurable rubric and parses a 0–10 score from the response.

**Acceptance criteria:**
- [ ] `app/scoring/llm_judge.py` implemented
- [ ] Rubric is a string field on `EvalRunCreate` (optional, has a sensible default)
- [ ] Judge model is configurable (default: `gpt-4o-mini`)
- [ ] Score is normalized to 0.0–1.0; `passed` threshold configurable (default: 0.7)
- [ ] Cost tracking: log token usage per judge call
- [ ] Rate limiting: max concurrent judge calls configurable to avoid API throttling

---

### Issue #5: Webhook notification on pass_rate regression

**Labels:** `enhancement`, `phase-3`

**Description:**

EvalForge should proactively notify teams when a new run's pass_rate drops below a threshold
compared to the previous run on the same dataset.

**Proposed configuration (per dataset):**
```json
{
  "alert_threshold": 0.05,
  "webhook_url": "https://hooks.slack.com/services/..."
}
```

If `previous_pass_rate - current_pass_rate > alert_threshold`, POST to the webhook.

**Acceptance criteria:**
- [ ] `DatasetAlert` model with `dataset_id`, `threshold`, `webhook_url`
- [ ] Alert evaluation runs after every completed eval run on the dataset
- [ ] Webhook payload includes run IDs, pass_rate delta, and a link to the diff endpoint
- [ ] Webhook delivery failures are logged but do not fail the eval run
- [ ] Alert configuration exposed via `POST /api/v1/datasets/{id}/alerts`

---

## Bug / Improvement Issues

---

### Issue #6: Add request ID to structured logs for request tracing

**Labels:** `improvement`, `observability`, `good-first-issue`

**Description:**

Currently all log lines from a request are indistinguishable if concurrent requests are logged interleaved.
Add a middleware that generates a `request_id` UUID per request and injects it into the structlog context.

**Implementation:**
- FastAPI middleware that calls `structlog.contextvars.bind_contextvars(request_id=...)`
- Response header `X-Request-ID` echoes the ID back to the caller
- All log lines within a request automatically include `request_id`

This is a self-contained improvement with no schema or API changes required.

---

### Issue #7: Paginated results should include next/prev page links (HATEOAS)

**Labels:** `improvement`, `api-design`, `good-first-issue`

**Description:**

List endpoints return `page` and `total` but no navigation links. Clients must compute
`/api/v1/runs/?page=2` themselves.

Add `links` to all paginated responses:
```json
{
  "items": [...],
  "total": 47,
  "page": 2,
  "page_size": 20,
  "links": {
    "self":  "/api/v1/runs/?page=2&page_size=20",
    "first": "/api/v1/runs/?page=1&page_size=20",
    "prev":  "/api/v1/runs/?page=1&page_size=20",
    "next":  "/api/v1/runs/?page=3&page_size=20",
    "last":  "/api/v1/runs/?page=3&page_size=20"
  }
}
```

`prev` and `next` are `null` when at the first or last page respectively.

---

### Issue #8: Add Alembic migration for GIN index on dataset rows JSONB

**Labels:** `performance`, `database`

**Description:**

As dataset volume grows, queries that filter on row content (future feature) will benefit
from a GIN index on the `rows` JSONB column.

This issue tracks adding the migration proactively before it becomes a bottleneck.

```sql
CREATE INDEX CONCURRENTLY ix_datasets_rows_gin ON datasets USING gin(rows);
```

Note: `CONCURRENTLY` avoids locking the table during index creation. Alembic's `execute()` supports this.
