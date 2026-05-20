from typing import TYPE_CHECKING

from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.eval_run import EvalRun


class Dataset(Base, UUIDMixin, TimestampMixin):
    """
    A versioned collection of prompt/expected_output pairs.

    Stored as JSONB for flexibility — row-level validation happens
    at the service layer via Pydantic before persistence.
    """

    __tablename__ = "datasets"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # [{"input": "...", "expected_output": "..."}]
    rows: Mapped[list[dict]] = mapped_column(JSONB, nullable=False)
    row_count: Mapped[int] = mapped_column(nullable=False)
    schema_version: Mapped[int] = mapped_column(nullable=False, default=1)

    eval_runs: Mapped[list["EvalRun"]] = relationship(
        "EvalRun", back_populates="dataset", lazy="noload"
    )

    def __repr__(self) -> str:
        return f"<Dataset id={self.id} name={self.name!r} rows={self.row_count}>"
