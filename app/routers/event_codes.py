from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.event_code import (
    EventCodeCreate,
    EventCodeResponse
)
from app.services.event_code_service import (
    create_event_code,
    get_active_event_codes,
    deactivate_event_code,
    DuplicateEventCodeError,
    EventCodeNotFoundError
)


router = APIRouter(
    prefix="/v1/event-codes",
    tags=["Event Codes"]
)


@router.post(
    "",
    response_model=EventCodeResponse,
    status_code=status.HTTP_201_CREATED
)
def register_event_code(
    request: EventCodeCreate,
    db: Session = Depends(get_db)
):

    try:

        return create_event_code(
            db=db,
            event_code=request.event_code,
            event_description=request.event_description,
            severity=request.severity
        )

    except DuplicateEventCodeError:

        raise HTTPException(
            status_code=409,
            detail="Event code is already registered"
        )


@router.get(
    "",
    response_model=list[EventCodeResponse]
)
def list_event_codes(
    db: Session = Depends(get_db)
):

    return get_active_event_codes(db)


@router.delete(
    "/{event_code}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_event_code(
    event_code: str,
    db: Session = Depends(get_db)
):

    event_code = event_code.strip().upper()

    try:

        deactivate_event_code(
            db=db,
            event_code=event_code
        )

    except EventCodeNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Active event code not found"
        )