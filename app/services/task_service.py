from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Task, Machine


class TaskNotFoundError(Exception):
    pass


class MachineNotFoundError(Exception):
    pass


def create_task(
    db: Session,
    machine_id: str,
    start_at: datetime,
    stop_at: datetime,
    interval_minutes: int
):

    # Check whether the machine exists

    machine = db.scalar(
        select(Machine).where(
            Machine.machine_id == machine_id
        )
    )

    if machine is None:
        raise MachineNotFoundError(machine_id)

    # Create the task

    task = Task(
        machine_id=machine_id,
        status="ACTIVE",
        start_at=start_at,
        stop_at=stop_at,
        interval_minutes=interval_minutes,
        last_processed_cursor=0,
        next_run_at=start_at
    )

    db.add(task)

    try:
        db.commit()
        db.refresh(task)

    except Exception:
        db.rollback()
        raise

    return task


def get_tasks(db: Session):

    statement = (
        select(Task)
        .order_by(Task.task_id.desc())
    )

    return db.scalars(statement).all()


def get_task(db: Session, task_id: int):

    task = db.get(Task, task_id)

    if task is None:
        raise TaskNotFoundError(task_id)

    return task


def pause_task(db: Session, task_id: int):

    task = get_task(db, task_id)

    if task.status == "DELETED":
        raise ValueError("Deleted tasks cannot be paused")

    if task.status == "COMPLETED":
        raise ValueError("Completed tasks cannot be paused")

    task.status = "PAUSED"

    db.commit()
    db.refresh(task)

    return task


def resume_task(db: Session, task_id: int):

    task = get_task(db, task_id)

    if task.status == "DELETED":
        raise ValueError("Deleted tasks cannot be resumed")

    if task.status == "COMPLETED":
        raise ValueError("Completed tasks cannot be resumed")

    now = datetime.now(timezone.utc)

    if now >= task.stop_at:
        task.status = "COMPLETED"

    else:
        task.status = "ACTIVE"

        # Make it eligible for processing immediately
        task.next_run_at = now

    db.commit()
    db.refresh(task)

    return task


def delete_task(db: Session, task_id: int):

    task = get_task(db, task_id)

    task.status = "DELETED"

    db.commit()

    return task