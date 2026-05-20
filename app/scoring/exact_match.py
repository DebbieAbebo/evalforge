"""
Exact-match scorer.

Deliberately kept pure (no I/O, no async) so it can be unit-tested
without any infrastructure. Scorer protocol is intentionally simple
to allow drop-in replacement with semantic scorers in Phase 2+.
"""

from dataclasses import dataclass

from app.schemas.eval_run import RowResult, RunMetrics


@dataclass(frozen=True)
class ScorerInput:
    input: str
    expected_output: str
    actual_output: str


def score_exact_match(item: ScorerInput) -> RowResult:
    """
    Binary exact match after normalizing whitespace and casing.

    Returns 1.0 on match, 0.0 on mismatch.
    Using normalized comparison so trailing newlines / casing
    differences don't cause spurious failures.
    """
    normalized_expected = item.expected_output.strip().lower()
    normalized_actual = item.actual_output.strip().lower()
    passed = normalized_expected == normalized_actual
    return RowResult(
        input=item.input,
        expected_output=item.expected_output,
        actual_output=item.actual_output,
        score=1.0 if passed else 0.0,
        passed=passed,
    )


def compute_metrics(results: list[RowResult]) -> RunMetrics:
    """Aggregate per-row results into run-level metrics."""
    if not results:
        return RunMetrics(total=0, passed=0, failed=0, pass_rate=0.0, mean_score=0.0)

    total = len(results)
    passed = sum(1 for r in results if r.passed)
    failed = total - passed
    pass_rate = passed / total
    mean_score = sum(r.score for r in results) / total

    return RunMetrics(
        total=total,
        passed=passed,
        failed=failed,
        pass_rate=round(pass_rate, 4),
        mean_score=round(mean_score, 4),
    )


def run_exact_match_scorer(
    items: list[ScorerInput],
) -> tuple[list[RowResult], RunMetrics]:
    """Entry point: score all items and return results + aggregate metrics."""
    results = [score_exact_match(item) for item in items]
    metrics = compute_metrics(results)
    return results, metrics
