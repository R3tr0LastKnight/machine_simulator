from datetime import datetime, timezone
from sqlalchemy import select
from app.database import SessionLocal
from app.models import Task
from app.celery_app import celery_app
from datetime import timedelta


def calculate_next_run(task, current_time):

    interval = timedelta(
        minutes=task.interval_minutes
    )

    elapsed = current_time - task.start_at

    completed_intervals = (
        elapsed // interval
    )

    return (
        task.start_at
        + ((completed_intervals + 1) * interval)
    )

@celery_app.task(
    name="app.workers.scheduler.dispatch_due_tasks"
)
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

            # Do not start a new run at or after stop_at

            if now >= task.stop_at:

                task.status = "COMPLETED"

                continue

            # Send the actual processing job to Redis

            from app.workers.processing import process_task

            process_task.delay(task.task_id)

            # Calculate the next scheduled occurrence

            next_run = calculate_next_run(
                task,
                now
            )

            if next_run >= task.stop_at:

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