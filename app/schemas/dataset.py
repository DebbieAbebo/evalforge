import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator


class DatasetRow(BaseModel):
    """A single evaluation example."""

    input: str = Field(..., min_length=1, description="The prompt or input text")
    expected_output: str = Field(..., min_length=1, description="The ground-truth output")
    metadata: dict | None = Field(default=None, description="Optional row-level metadata")


class DatasetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    rows: list[DatasetRow] = Field(..., min_length=1)

    @field_validator("rows")
    @classmethod
    def rows_not_empty(cls, v: list[DatasetRow]) -> list[DatasetRow]:
        if not v:
            raise ValueError("Dataset must contain at least one row")
        return v

    @field_validator("name")
    @classmethod
    def name_stripped(cls, v: str) -> str:
        return v.strip()


class DatasetRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    row_count: int
    schema_version: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DatasetReadWithRows(DatasetRead):
    rows: list[DatasetRow]


class DatasetListResponse(BaseModel):
    items: list[DatasetRead]
    total: int
    page: int
    page_size: int
