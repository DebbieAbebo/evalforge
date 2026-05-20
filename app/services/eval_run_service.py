import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.dataset import Dataset
from app.models.eval_run import EvalRun, RunStatus
from app.schemas.dataset import DatasetRow
from app.schemas.eval_run import (
    EvalRunCreate,
    EvalRunListResponse,
    EvalRunRead,
    EvalRunReadWithResults,
    RowResult,
    RunMetrics,
)
from app.scoring.exact_match import ScorerInput
from app.scoring.registry import get_scorer
from app.services.dataset_service import DatasetNotFoundError, get_dataset

logger = get_logger(__name__)


class EvalRunNotFoundError(Exception):
    def __init__(self, run_id: uuid.UUID) -> None:
        self.run_id = run_id
        super().__init__(f"EvalRun {run_id} not found")


async def create_and_execute_run(
    db: AsyncSession,
    payload: EvalRunCreate,
    # In Phase 2+, actual_outputs come from a real LLM call.
    # For now, accept them as an explicit input to keep Phase 1 honest.
    actual_outputs: list[str],
) -> EvalRun:
    """
    Create an eval run, execute the scorer, and persist results.

    Design note: scoring is synchronous and in-process for Phase 1.
    Phase 2 will extract this into a background task queue.
    """
    dataset = await get_dataset(db, payload.dataset_id)

    if len(actual_outputs) != dataset.row_count:
        raise ValueError(
            f"Expected {dataset.row_count} actual_outputs, got {len(actual_outputs)}"
        )

    run = EvalRun(
        dataset_id=dataset.id,
        model_id=payload.model_id,
        scorer=payload.scorer,
        status=RunStatus.RUNNING,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()

    logger.info(
        "eval_run.started",
        run_id=str(run.id),
        dataset_id=str(dataset.id),
        model_id=payload.model_id,
        scorer=payload.scorer,
    )

    try:
        dataset_rows = [DatasetRow(**row) for row in dataset.rows]
        scorer_inputs = [
            ScorerInput(
                input=row.input,
                expected_output=row.expected_output,
                actual_output=actual_output,
            )
            for row, actual_output in zip(dataset_rows, actual_outputs, strict=True)
        ]

        scorer_fn = get_scorer(payload.scorer)
        results, metrics = scorer_fn(scorer_inputs)

        run.results = [r.model_dump() for r in results]
        run.metrics = metrics.model_dump()
        run.status = RunStatus.COMPLETED
        run.completed_at = datetime.now(timezone.utc)

        logger.info(
            "eval_run.completed",
            run_id=str(run.id),
            pass_rate=metrics.pass_rate,
            total=metrics.total,
        )

    except Exception as exc:
        run.status = RunStatus.FAILED
        run.error_message = str(exc)
        run.completed_at = datetime.now(timezone.utc)
        logger.error("eval_run.failed", run_id=str(run.id), error=str(exc))
        raise

    await db.flush()
    return run


async def get_run(db: AsyncSession, run_id: uuid.UUID) -> EvalRun:
    result = await db.execute(select(EvalRun).where(EvalRun.id == run_id))
    run = result.scalar_one_or_none()
    if run is None:
        raise EvalRunNotFoundError(run_id)
    return run


async def list_runs(
    db: AsyncSession,
    dataset_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> EvalRunListResponse:
    offset = (page - 1) * page_size

    base_query = select(EvalRun)
    count_query = select(func.count()).select_from(EvalRun)

    if dataset_id is not None:
        base_query = base_query.where(EvalRun.dataset_id == dataset_id)
        count_query = count_query.where(EvalRun.dataset_id == dataset_id)

    count_result = await db.execute(count_query)
    total = count_result.scalar_one()

    result = await db.execute(
        base_query.order_by(EvalRun.created_at.desc()).offset(offset).limit(page_size)
    )
    runs = list(result.scalars().all())

    return EvalRunListResponse(
        items=[EvalRunRead.model_validate(r) for r in runs],
        total=total,
        page=page,
        page_size=page_size,
    )
