from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import EventCode


class DuplicateEventCodeError(Exception):
    pass


class EventCodeNotFoundError(Exception):
    pass


def create_event_code(
    db: Session,
    event_code: str,
    event_description: str | None,
    severity: str
):

    existing = db.scalar(
        select(EventCode).where(
            EventCode.event_code == event_code,
            EventCode.is_active == True
        )
    )

    if existing:
        raise DuplicateEventCodeError(event_code)

    rule = EventCode(
        event_code=event_code,
        event_description=event_description,
        severity=severity,
        is_active=True
    )

    db.add(rule)

    try:
        db.commit()
        db.refresh(rule)

    except Exception:
        db.rollback()
        raise

    return rule


def get_active_event_codes(db: Session):

    statement = (
        select(EventCode)
        .where(EventCode.is_active == True)
        .order_by(EventCode.event_code.asc())
    )

    return db.scalars(statement).all()


def deactivate_event_code(
    db: Session,
    event_code: str
):

    rule = db.scalar(
        select(EventCode).where(
            EventCode.event_code == event_code,
            EventCode.is_active == True
        )
    )

    if rule is None:
        raise EventCodeNotFoundError(event_code)

    rule.is_active = False

    db.commit()

    return rule