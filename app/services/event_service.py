from datetime import datetime

from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session

from app.models import ProcessedEvent


def get_events(
    db: Session,
    machine_id: str | None = None,
    event_code: str | None = None,
    severity: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int = 1,
    page_size: int = 20,
):
    # Start with a query for all processed events.
    statement = select(ProcessedEvent)

    # Apply filters.
    if machine_id:
        statement = statement.where(
            ProcessedEvent.machine_id == machine_id
        )

    if event_code:
        statement = statement.where(
            ProcessedEvent.event_code == event_code.strip().upper()
        )

    if severity:
        statement = statement.where(
            ProcessedEvent.severity == severity.upper()
        )

    if start_time:
        statement = statement.where(
            ProcessedEvent.timestamp >= start_time
        )

    if end_time:
        statement = statement.where(
            ProcessedEvent.timestamp <= end_time
        )

    # Count matching records before pagination.
    count_statement = select(func.count()).select_from(
        statement.subquery()
    )

    total_count = db.scalar(count_statement) or 0

    # Sort newest first, with event_id as a tie-breaker.
    statement = statement.order_by(
        desc(ProcessedEvent.timestamp),
        desc(ProcessedEvent.event_id)
    )

    # Apply pagination.
    offset = (page - 1) * page_size

    statement = statement.offset(offset).limit(page_size)

    items = db.scalars(statement).all()

    return {
        "items": items,
        "total_count": total_count,
        "page": page,
        "page_size": page_size,
    }