from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    ForeignKey,
    Index
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Task(Base):

    __tablename__ = "tasks"

    __table_args__ = (
        Index(
            "idx_tasks_status_next_run",
            "status",
            "next_run_at"
        ),
    )

    task_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    machine_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("machines.machine_id"),
        nullable=False,
        index=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        nullable=False
    )

    start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    stop_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    interval_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    last_processed_cursor: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    next_run_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )