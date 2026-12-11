from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Task, Machine


# Custom exceptions
class TaskNotFoundError(Exception):
    pass


class MachineNotFoundError(Exception):
    pass


def ensure_utc(value: datetime) -> datetime:
    """
    Convert a datetime to timezone-aware UTC.

    SQLite may return naive datetime values even when
    DateTime(timezone=True) is configured.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def create_task(
    db: Session,
    machine_id: str,
    start_at: datetime,
    stop_at: datetime,
    interval_minutes: int
):
    """
    Create a scheduled equipment monitoring task.
    """

    # Check whether the machine exists.
    machine = db.scalar(
        select(Machine).where(Machine.machine_id == machine_id)
    )

    if machine is None:
        raise MachineNotFoundError("Machine not found")

    start_at = ensure_utc(start_at)
    stop_at = ensure_utc(stop_at)

    if stop_at <= start_at:
        raise ValueError("Stop time must be after start time")

    if interval_minutes <= 0:
        raise ValueError("Interval must be positive")

    task = Task(
        machine_id=machine_id,
        start_at=start_at,
        stop_at=stop_at,
        interval_minutes=interval_minutes,
        status="ACTIVE",
        last_processed_cursor=0,
        next_run_at=start_at
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    return task


def get_task(db: Session, task_id: int):
    """
    Retrieve a task by its ID.
    """

    task = db.get(Task, task_id)

    if task is None:
        raise TaskNotFoundError("Task not found")

    return task


def get_tasks(db: Session):
    """
    Retrieve all tasks.
    """

    statement = (
        select(Task)
        .order_by(Task.task_id.desc())
    )

    return db.scalars(statement).all()


def pause_task(db: Session, task_id: int):
    """
    Pause an active task.
    """

    task = get_task(db, task_id)

    if task.status == "DELETED":
        raise ValueError("Deleted tasks cannot be paused")

    if task.status == "COMPLETED":
        raise ValueError("Completed tasks cannot be paused")

    if task.status == "PAUSED":
        return task

    task.status = "PAUSED"

    db.commit()
    db.refresh(task)

    return task


def resume_task(db: Session, task_id: int):
    """
    Resume a paused task.

    The previous cursor is preserved so previously
    processed events are not downloaded again.
    """

    task = get_task(db, task_id)

    if task.status == "DELETED":
        raise ValueError("Deleted tasks cannot be resumed")

    if task.status == "COMPLETED":
        raise ValueError("Completed tasks cannot be resumed")

    now = datetime.now(timezone.utc)

    # Normalize the database datetime before comparing.
    stop_at = ensure_utc(task.stop_at)

    if now >= stop_at:
        task.status = "COMPLETED"

        db.commit()
        db.refresh(task)

        raise ValueError("Task has already passed its stop time")

    task.status = "ACTIVE"

    # Schedule an immediate run after resuming.
    task.next_run_at = now

    # Do not reset last_processed_cursor.
    db.commit()
    db.refresh(task)

    return task


def delete_task(db: Session, task_id: int):
    """
    Soft-delete a task.

    The database record remains available for
    historical execution records.
    """

    task = get_task(db, task_id)

    if task.status == "DELETED":
        return task

    task.status = "DELETED"

    db.commit()
    db.refresh(task)

    return task
