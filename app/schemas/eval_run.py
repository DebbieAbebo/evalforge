import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.eval_run import RunStatus


class EvalRunCreate(BaseModel):
    dataset_id: uuid.UUID
    model_id: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="The LLM identifier, e.g. 'gpt-4o-mini' or 'claude-3-haiku'",
    )
    scorer: Literal["exact_match"] = Field(
        default="exact_match",
        description="Scoring strategy to apply",
    )


class RowResult(BaseModel):
    input: str
    expected_output: str
    actual_output: str
    score: float = Field(ge=0.0, le=1.0)
    passed: bool


class RunMetrics(BaseModel):
    total: int
    passed: int
    failed: int
    pass_rate: float = Field(ge=0.0, le=1.0)
    mean_score: float = Field(ge=0.0, le=1.0)


class EvalRunRead(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    model_id: str
    scorer: str
    status: RunStatus
    metrics: RunMetrics | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EvalRunReadWithResults(EvalRunRead):
    results: list[RowResult] | None


class EvalRunListResponse(BaseModel):
    items: list[EvalRunRead]
    total: int
    page: int
    page_size: int
