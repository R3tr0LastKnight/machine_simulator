from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    UniqueConstraint,
    Index,
    ForeignKey
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ProcessedEvent(Base):

    __tablename__ = "processed_events"

    __table_args__ = (

        UniqueConstraint(
            "machine_id",
            "cursor",
            name="uq_processed_machine_cursor"
        ),

        Index(
            "idx_processed_machine_timestamp",
            "machine_id",
            "timestamp"
        ),

        Index(
            "idx_processed_event_code",
            "event_code"
        ),

        Index(
            "idx_processed_severity",
            "severity"
        )
    )

    event_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    machine_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("machines.machine_id"),
        nullable=False
    )

    cursor: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    event_code: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )