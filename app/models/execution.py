from datetime import datetime, timezone

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    ForeignKey,
    Text,
    Index
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Execution(Base):

    __tablename__ = "executions"

    __table_args__ = (
        Index(
            "idx_executions_task_started",
            "task_id",
            "started_at"
        ),
    )

    execution_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    task_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("tasks.task_id"),
        nullable=False,
        index=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="RUNNING",
        nullable=False
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    file_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    start_cursor: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    end_cursor: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    records_downloaded: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    matching_events_stored: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )