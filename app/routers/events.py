from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.event import EventListResponse
from app.services.event_service import get_events


router = APIRouter(
    prefix="/v1/events",
    tags=["Events"]
)


@router.get("", response_model=EventListResponse)
def list_events(
    machine_id: str | None = None,
    event_code: str | None = None,
    severity: str | None = Query(
        default=None,
        pattern="^(INFO|WARNING|CRITICAL)$"
    ),
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    # Validate time range.
    if start_time and end_time:
        if start_time.tzinfo is None or end_time.tzinfo is None:
            raise HTTPException(
                status_code=422,
                detail="Time filters must include timezone information"
            )

        if start_time > end_time:
            raise HTTPException(
                status_code=422,
                detail="start_time cannot be later than end_time"
            )

    return get_events(
        db=db,
        machine_id=machine_id,
        event_code=event_code,
        severity=severity,
        start_time=start_time,
        end_time=end_time,
        page=page,
        page_size=page_size,
    )