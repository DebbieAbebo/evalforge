import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.schemas.eval_run import (
    EvalRunCreate,
    EvalRunListResponse,
    EvalRunRead,
    EvalRunReadWithResults,
)
from app.services.dataset_service import DatasetNotFoundError
from app.services.eval_run_service import (
    EvalRunNotFoundError,
    create_and_execute_run,
    get_run,
    list_runs,
)

router = APIRouter(prefix="/runs", tags=["eval-runs"])

DbDep = Annotated[AsyncSession, Depends(get_db_session)]


class EvalRunRequest(EvalRunCreate):
    """
    Extended run request that accepts actual model outputs inline.

    Phase 1: caller supplies outputs directly.
    Phase 2+: platform will call the model itself via provider adapters.
    """

    actual_outputs: list[str]


@router.post(
    "/",
    response_model=EvalRunRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an evaluation run",
)
async def submit_run(payload: EvalRunRequest, db: DbDep) -> EvalRunRead:
    try:
        run = await create_and_execute_run(
            db=db,
            payload=EvalRunCreate(
                dataset_id=payload.dataset_id,
                model_id=payload.model_id,
                scorer=payload.scorer,
            ),
            actual_outputs=payload.actual_outputs,
        )
    except DatasetNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "DATASET_NOT_FOUND", "message": str(exc)},
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "VALIDATION_ERROR", "message": str(exc)},
        )
    return EvalRunRead.model_validate(run)


@router.get(
    "/",
    response_model=EvalRunListResponse,
    summary="List eval runs with optional dataset filter",
)
async def get_runs(
    db: DbDep,
    dataset_id: uuid.UUID | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EvalRunListResponse:
    return await list_runs(db, dataset_id=dataset_id, page=page, page_size=page_size)


@router.get(
    "/{run_id}",
    response_model=EvalRunReadWithResults,
    summary="Get a specific run with full per-row results",
)
async def get_run_by_id(run_id: uuid.UUID, db: DbDep) -> EvalRunReadWithResults:
    try:
        run = await get_run(db, run_id)
    except EvalRunNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "RUN_NOT_FOUND", "message": f"Run {run_id} not found"},
        )
    return EvalRunReadWithResults.model_validate(run)
