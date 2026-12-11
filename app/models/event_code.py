from datetime import datetime, timezone

from sqlalchemy import (
    Integer,
    String,
    Boolean,
    DateTime,
    Index,
    text
)
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class EventCode(Base):

    __tablename__ = "event_codes"

    __table_args__ = (
        Index(
            "uq_active_event_code",
            "event_code",
            unique=True,
            postgresql_where=text("is_active = TRUE"),
            sqlite_where=text("is_active = 1")
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    event_code: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )

    event_description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    severity: Mapped[str] = mapped_column(
        String(20),
        default="INFO",
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )