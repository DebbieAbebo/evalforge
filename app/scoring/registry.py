"""
Scorer registry.

New scorers (semantic similarity, LLM-as-judge, regex, etc.)
are registered here and become available to the API automatically.
"""

from typing import Callable, Literal

from app.scoring.exact_match import ScorerInput, run_exact_match_scorer
from app.schemas.eval_run import RowResult, RunMetrics

ScorerName = Literal["exact_match"]

ScorerFn = Callable[
    [list[ScorerInput]],
    tuple[list[RowResult], RunMetrics],
]

_REGISTRY: dict[str, ScorerFn] = {
    "exact_match": run_exact_match_scorer,
}


def get_scorer(name: str) -> ScorerFn:
    try:
        return _REGISTRY[name]
    except KeyError:
        available = ", ".join(_REGISTRY.keys())
        raise ValueError(f"Unknown scorer: {name!r}. Available: {available}") from None


def list_scorers() -> list[str]:
    return list(_REGISTRY.keys())
