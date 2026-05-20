import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.dataset import Dataset
from app.schemas.dataset import DatasetCreate, DatasetListResponse, DatasetRead

logger = get_logger(__name__)


class DatasetNotFoundError(Exception):
    def __init__(self, dataset_id: uuid.UUID) -> None:
        self.dataset_id = dataset_id
        super().__init__(f"Dataset {dataset_id} not found")


async def create_dataset(db: AsyncSession, payload: DatasetCreate) -> Dataset:
    rows_as_dicts: list[dict[str, Any]] = [
        row.model_dump() for row in payload.rows
    ]

    dataset = Dataset(
        name=payload.name,
        description=payload.description,
        rows=rows_as_dicts,
        row_count=len(payload.rows),
    )
    db.add(dataset)
    await db.flush()  # Get ID before commit

    logger.info(
        "dataset.created",
        dataset_id=str(dataset.id),
        name=dataset.name,
        row_count=dataset.row_count,
    )
    return dataset


async def get_dataset(db: AsyncSession, dataset_id: uuid.UUID) -> Dataset:
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if dataset is None:
        raise DatasetNotFoundError(dataset_id)
    return dataset


async def list_datasets(
    db: AsyncSession, page: int = 1, page_size: int = 20
) -> DatasetListResponse:
    offset = (page - 1) * page_size

    count_result = await db.execute(select(func.count()).select_from(Dataset))
    total = count_result.scalar_one()

    result = await db.execute(
        select(Dataset)
        .order_by(Dataset.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    datasets = list(result.scalars().all())

    return DatasetListResponse(
        items=[DatasetRead.model_validate(d) for d in datasets],
        total=total,
        page=page,
        page_size=page_size,
    )
