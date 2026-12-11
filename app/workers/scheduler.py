from datetime import datetime, timezone, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Task
from app.celery_app import celery_app


def ensure_utc(value):
    """Normalize datetime values to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def calculate_next_run(task, current_time):
    """
    Calculate the next scheduled run.

    The schedule remains anchored to start_at.

    Example:
        start_at = 08:00
        interval = 5 minutes

        Runs at:
        08:00, 08:05, 08:10, 08:15...
    """

    start_at = ensure_utc(task.start_at)
    current_time = ensure_utc(current_time)

    interval = timedelta(minutes=task.interval_minutes)

    elapsed = current_time - start_at

    completed_intervals = elapsed // interval

    next_run = start_at + (
        (completed_intervals + 1) * interval
    )

    return next_run


@celery_app.task(name="app.workers.scheduler.dispatch_due_tasks")
def dispatch_due_tasks():

    db = SessionLocal()

    try:

        now = datetime.now(timezone.utc)

        statement = (
            select(Task)
            .where(
                Task.status == "ACTIVE",
                Task.next_run_at <= now
            )
            .order_by(Task.next_run_at.asc())
        )

        due_tasks = db.scalars(statement).all()

        for task in due_tasks:

            stop_at = ensure_utc(task.stop_at)

            # Do not start a new execution at or after stop_at.
            if now >= stop_at:

                task.status = "COMPLETED"
                continue

            # Dispatch asynchronous processing.
            from app.workers.processing import process_task

            process_task.delay(task.task_id)

            # Calculate the next scheduled execution.
            next_run = calculate_next_run(task, now)

            if next_run >= stop_at:

                task.status = "COMPLETED"

            else:

                task.next_run_at = next_run

        db.commit()

    except Exception as error:

        db.rollback()

        print(f"Scheduler error: {error}")

        raise

    finally:

        db.close()