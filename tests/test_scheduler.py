from datetime import datetime, timezone, timedelta
from types import SimpleNamespace

from sqlalchemy.orm import sessionmaker

from app.models import Machine, Task
import app.workers.scheduler as scheduler
import app.workers.processing as processing


def create_machine(db_session):

    machine = Machine(
        machine_id="ETCH-SCHEDULER",
        last_generated_cursor=0
    )

    db_session.add(machine)
    db_session.commit()

    return machine


def create_scheduled_task(
    db_session,
    status="ACTIVE",
    stop_offset_hours=2
):

    now = datetime.now(timezone.utc)

    task = Task(
        machine_id="ETCH-SCHEDULER",
        status=status,
        start_at=now - timedelta(minutes=10),
        stop_at=now + timedelta(hours=stop_offset_hours),
        interval_minutes=5,
        last_processed_cursor=0,
        next_run_at=now - timedelta(minutes=1)
    )

    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)

    return task


def test_calculate_next_run():

    start = datetime(
        2026, 12, 11, 8, 0,
        tzinfo=timezone.utc
    )

    task = SimpleNamespace(
        start_at=start,
        interval_minutes=5
    )

    current_time = datetime(
        2026, 12, 11, 8, 6,
        tzinfo=timezone.utc
    )

    next_run = scheduler.calculate_next_run(
        task,
        current_time
    )

    assert next_run == datetime(
        2026, 12, 11, 8, 10,
        tzinfo=timezone.utc
    )


def test_scheduler_dispatches_due_active_task(
    db_session,
    monkeypatch
):

    create_machine(db_session)

    task = create_scheduled_task(db_session)

    dispatched_tasks = []

    # Use the test database instead of the real database.
    TestSessionLocal = sessionmaker(
        bind=db_session.get_bind(),
        expire_on_commit=False
    )

    monkeypatch.setattr(
        scheduler,
        "SessionLocal",
        TestSessionLocal
    )

    # Prevent an actual Celery/Redis call.
    monkeypatch.setattr(
        processing.process_task,
        "delay",
        lambda task_id: dispatched_tasks.append(task_id)
    )

    scheduler.dispatch_due_tasks()

    assert task.task_id in dispatched_tasks


def test_scheduler_does_not_dispatch_paused_task(
    db_session,
    monkeypatch
):

    create_machine(db_session)

    task = create_scheduled_task(
        db_session,
        status="PAUSED"
    )

    dispatched_tasks = []

    TestSessionLocal = sessionmaker(
        bind=db_session.get_bind(),
        expire_on_commit=False
    )

    monkeypatch.setattr(
        scheduler,
        "SessionLocal",
        TestSessionLocal
    )

    monkeypatch.setattr(
        processing.process_task,
        "delay",
        lambda task_id: dispatched_tasks.append(task_id)
    )

    scheduler.dispatch_due_tasks()

    assert task.task_id not in dispatched_tasks


def test_scheduler_completes_task_after_stop_time(
    db_session,
    monkeypatch
):

    create_machine(db_session)

    task = create_scheduled_task(
        db_session,
        stop_offset_hours=-1
    )

    dispatched_tasks = []

    TestSessionLocal = sessionmaker(
        bind=db_session.get_bind(),
        expire_on_commit=False
    )

    monkeypatch.setattr(
        scheduler,
        "SessionLocal",
        TestSessionLocal
    )

    monkeypatch.setattr(
        processing.process_task,
        "delay",
        lambda task_id: dispatched_tasks.append(task_id)
    )

    scheduler.dispatch_due_tasks()

    db_session.expire_all()

    updated_task = db_session.get(Task, task.task_id)

    assert updated_task.status == "COMPLETED"

    assert task.task_id not in dispatched_tasks
