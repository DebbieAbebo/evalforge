import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin
from app.models.dataset import Dataset


class RunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class EvalRun(Base, UUIDMixin, TimestampMixin):
    """
    A single evaluation run against a dataset.

    Captures the scorer used, per-row results, aggregate metrics,
    and run status — enabling historical diffing and regression detection.
    """

    __tablename__ = "eval_runs"

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Identifier of the LLM being evaluated, e.g. gpt-4o-mini",
    )
    scorer: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="exact_match",
        comment="Scorer strategy name",
    )
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=RunStatus.PENDING,
        index=True,
    )
    # [{"input": "...", "expected": "...", "actual": "...", "score": 1.0, "pass": true}]
    results: Mapped[list[dict] | None] = mapped_column(JSONB, nullable=True)
    # {"accuracy": 0.92, "pass_rate": 0.92, "total": 50, "passed": 46}
    metrics: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="eval_runs")

    def __repr__(self) -> str:
        return f"<EvalRun id={self.id} model={self.model_id!r} status={self.status}>"
