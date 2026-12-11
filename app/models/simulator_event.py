from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    UniqueConstraint,
    ForeignKey
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SimulatorEvent(Base):

    __tablename__ = "simulator_events"

    __table_args__ = (
        UniqueConstraint(
            "machine_id",
            "cursor",
            name="unique_simulator_machine_cursor"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    machine_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("machines.machine_id"),
        nullable=False,
        index=True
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