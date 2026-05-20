"""
Unit tests for the exact-match scorer.

These tests have zero infrastructure dependencies — no DB, no HTTP.
They validate the scoring logic in complete isolation.
"""

import pytest

from app.scoring.exact_match import (
    ScorerInput,
    compute_metrics,
    run_exact_match_scorer,
    score_exact_match,
)
from app.schemas.eval_run import RowResult


def _make_input(expected: str, actual: str) -> ScorerInput:
    return ScorerInput(input="test prompt", expected_output=expected, actual_output=actual)


class TestScoreExactMatch:
    def test_exact_match_passes(self) -> None:
        result = score_exact_match(_make_input("Paris", "Paris"))
        assert result.passed is True
        assert result.score == 1.0

    def test_mismatch_fails(self) -> None:
        result = score_exact_match(_make_input("Paris", "London"))
        assert result.passed is False
        assert result.score == 0.0

    def test_case_insensitive(self) -> None:
        result = score_exact_match(_make_input("Paris", "paris"))
        assert result.passed is True

    def test_whitespace_normalized(self) -> None:
        result = score_exact_match(_make_input("Paris", "  Paris  "))
        assert result.passed is True

    def test_trailing_newline_normalized(self) -> None:
        result = score_exact_match(_make_input("4", "4\n"))
        assert result.passed is True

    def test_empty_strings_match(self) -> None:
        result = score_exact_match(_make_input("", ""))
        assert result.passed is True

    def test_result_preserves_original_values(self) -> None:
        item = ScorerInput(
            input="What is 2+2?",
            expected_output="4",
            actual_output="four",
        )
        result = score_exact_match(item)
        assert result.input == "What is 2+2?"
        assert result.expected_output == "4"
        assert result.actual_output == "four"
        assert result.passed is False


class TestComputeMetrics:
    def test_all_pass(self) -> None:
        results = [
            RowResult(input="q", expected_output="a", actual_output="a", score=1.0, passed=True),
            RowResult(input="q", expected_output="b", actual_output="b", score=1.0, passed=True),
        ]
        metrics = compute_metrics(results)
        assert metrics.total == 2
        assert metrics.passed == 2
        assert metrics.failed == 0
        assert metrics.pass_rate == 1.0
        assert metrics.mean_score == 1.0

    def test_all_fail(self) -> None:
        results = [
            RowResult(input="q", expected_output="a", actual_output="x", score=0.0, passed=False),
        ]
        metrics = compute_metrics(results)
        assert metrics.pass_rate == 0.0
        assert metrics.mean_score == 0.0

    def test_mixed_results(self) -> None:
        results = [
            RowResult(input="q", expected_output="a", actual_output="a", score=1.0, passed=True),
            RowResult(input="q", expected_output="b", actual_output="x", score=0.0, passed=False),
            RowResult(input="q", expected_output="c", actual_output="c", score=1.0, passed=True),
            RowResult(input="q", expected_output="d", actual_output="y", score=0.0, passed=False),
        ]
        metrics = compute_metrics(results)
        assert metrics.total == 4
        assert metrics.passed == 2
        assert metrics.failed == 2
        assert metrics.pass_rate == 0.5
        assert metrics.mean_score == 0.5

    def test_empty_results(self) -> None:
        metrics = compute_metrics([])
        assert metrics.total == 0
        assert metrics.pass_rate == 0.0


class TestRunExactMatchScorer:
    def test_end_to_end(self) -> None:
        inputs = [
            ScorerInput("q1", "Paris", "Paris"),
            ScorerInput("q2", "London", "Madrid"),
            ScorerInput("q3", "4", "4"),
        ]
        results, metrics = run_exact_match_scorer(inputs)

        assert len(results) == 3
        assert results[0].passed is True
        assert results[1].passed is False
        assert results[2].passed is True
        assert metrics.total == 3
        assert metrics.passed == 2
        assert round(metrics.pass_rate, 4) == round(2 / 3, 4)
