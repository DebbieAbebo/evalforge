import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.schemas.dataset import DatasetCreate, DatasetListResponse, DatasetRead, DatasetReadWithRows
from app.schemas.dataset import DatasetRow
from app.services.dataset_service import (
    DatasetNotFoundError,
    create_dataset,
    get_dataset,
    list_datasets,
)

router = APIRouter(prefix="/datasets", tags=["datasets"])

DbDep = Annotated[AsyncSession, Depends(get_db_session)]


@router.post(
    "/",
    response_model=DatasetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a new evaluation dataset",
)
async def upload_dataset(payload: DatasetCreate, db: DbDep) -> DatasetRead:
    dataset = await create_dataset(db, payload)
    return DatasetRead.model_validate(dataset)


@router.get(
    "/",
    response_model=DatasetListResponse,
    summary="List all datasets",
)
async def get_datasets(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DatasetListResponse:
    return await list_datasets(db, page=page, page_size=page_size)


@router.get(
    "/{dataset_id}",
    response_model=DatasetReadWithRows,
    summary="Get dataset with full row data",
)
async def get_dataset_by_id(dataset_id: uuid.UUID, db: DbDep) -> DatasetReadWithRows:
    try:
        dataset = await get_dataset(db, dataset_id)
    except DatasetNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "DATASET_NOT_FOUND", "message": f"Dataset {dataset_id} not found"},
        )
    rows = [DatasetRow(**row) for row in dataset.rows]
    return DatasetReadWithRows(
        id=dataset.id,
        name=dataset.name,
        description=dataset.description,
        row_count=dataset.row_count,
        schema_version=dataset.schema_version,
        rows=rows,
        created_at=dataset.created_at,
        updated_at=dataset.updated_at,
    )
