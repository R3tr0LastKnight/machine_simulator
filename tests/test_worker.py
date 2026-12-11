from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

import app.workers.processing as processing

from app.models import (
    Machine,
    Task,
    EventCode,
    Execution,
    ProcessedEvent
)


# --------------------------------------------------
# Fake HTTP responses
# --------------------------------------------------

class FakeResponse:

    def __init__(self, status_code, json_data=None, text=""):
        self.status_code = status_code
        self._json_data = json_data
        self.text = text

    def json(self):
        return self._json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP Error: {self.status_code}")


class FakeClient:

    def __init__(self, post_response, get_response=None):
        self.post_response = post_response
        self.get_response = get_response

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def post(self, *args, **kwargs):
        return self.post_response

    def get(self, *args, **kwargs):
        return self.get_response


# --------------------------------------------------
# Database setup helpers
# --------------------------------------------------

def create_worker_data(db_session):

    machine = Machine(
        machine_id="ETCH-WORKER",
        last_generated_cursor=0
    )

    db_session.add(machine)
    db_session.commit()

    rule = EventCode(
        event_code="TEMP_HIGH",
        severity="WARNING",
        is_active=True
    )

    db_session.add(rule)

    task = Task(
        machine_id="ETCH-WORKER",
        status="ACTIVE",
        start_at=datetime.now(timezone.utc) - timedelta(hours=1),
        stop_at=datetime.now(timezone.utc) + timedelta(hours=2),
        interval_minutes=5,
        last_processed_cursor=0,
        next_run_at=datetime.now(timezone.utc)
    )

    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)

    return task


def setup_worker_session(db_session, monkeypatch):

    TestSessionLocal = sessionmaker(
        bind=db_session.get_bind(),
        expire_on_commit=False
    )

    monkeypatch.setattr(
        processing,
        "SessionLocal",
        TestSessionLocal
    )


def setup_successful_simulator(monkeypatch):

    metadata = {
        "machine_id": "ETCH-WORKER",
        "file_name": "snapshot.csv",
        "start_cursor": 1,
        "end_cursor": 3,
        "download_url": "/v1/simulator/files/snapshot.csv"
    }

    csv_content = (
        "cursor,timestamp,event_code\n"
        "1,2026-12-11T08:00:00+00:00,TEMP_HIGH\n"
        "2,2026-12-11T08:01:00+00:00,NORMAL_OPERATION\n"
        "3,2026-12-11T08:02:00+00:00,MOTOR_FAILURE\n"
    )

    fake_client = FakeClient(
        post_response=FakeResponse(
            status_code=200,
            json_data=metadata
        ),
        get_response=FakeResponse(
            status_code=200,
            text=csv_content
        )
    )

    monkeypatch.setattr(
        processing.httpx,
        "Client",
        lambda timeout: fake_client
    )


# --------------------------------------------------
# Test 1: Successful processing
# --------------------------------------------------

def test_worker_success(
    db_session,
    monkeypatch
):

    task = create_worker_data(db_session)

    setup_worker_session(db_session, monkeypatch)

    setup_successful_simulator(monkeypatch)

    result = processing.process_task.run(task.task_id)

    assert result["status"] == "SUCCESS"

    assert result["records_downloaded"] == 3

    assert result["matching_events_stored"] == 1

    db_session.expire_all()

    updated_task = db_session.get(Task, task.task_id)

    assert updated_task.last_processed_cursor == 3

    events = db_session.scalars(
        select(ProcessedEvent)
    ).all()

    assert len(events) == 1

    assert events[0].event_code == "TEMP_HIGH"

    assert events[0].severity == "WARNING"

    executions = db_session.scalars(
        select(Execution)
    ).all()

    assert len(executions) == 1

    assert executions[0].status == "SUCCESS"


# --------------------------------------------------
# Test 2: No new events
# --------------------------------------------------

def test_worker_skips_when_no_new_events(
    db_session,
    monkeypatch
):

    task = create_worker_data(db_session)

    setup_worker_session(db_session, monkeypatch)

    fake_client = FakeClient(
        post_response=FakeResponse(
            status_code=204
        )
    )

    monkeypatch.setattr(
        processing.httpx,
        "Client",
        lambda timeout: fake_client
    )

    result = processing.process_task.run(task.task_id)

    assert result["status"] == "SKIPPED"

    db_session.expire_all()

    updated_task = db_session.get(Task, task.task_id)

    assert updated_task.last_processed_cursor == 0

    execution = db_session.scalars(
        select(Execution)
    ).first()

    assert execution.status == "SKIPPED"


# --------------------------------------------------
# Test 3: Malformed CSV
# --------------------------------------------------

def test_worker_failure_does_not_advance_cursor(
    db_session,
    monkeypatch
):

    task = create_worker_data(db_session)

    setup_worker_session(db_session, monkeypatch)

    metadata = {
        "machine_id": "ETCH-WORKER",
        "file_name": "broken.csv",
        "start_cursor": 1,
        "end_cursor": 2,
        "download_url": "/v1/simulator/files/broken.csv"
    }

    invalid_csv = (
        "wrong,headers,here\n"
        "1,2026-12-11T08:00:00+00:00,TEMP_HIGH\n"
    )

    fake_client = FakeClient(
        post_response=FakeResponse(
            status_code=200,
            json_data=metadata
        ),
        get_response=FakeResponse(
            status_code=200,
            text=invalid_csv
        )
    )

    monkeypatch.setattr(
        processing.httpx,
        "Client",
        lambda timeout: fake_client
    )

    try:
        processing.process_task.run(task.task_id)
        assert False, "Expected CSV validation to fail"

    except Exception:
        pass

    db_session.expire_all()

    updated_task = db_session.get(Task, task.task_id)

    assert updated_task.last_processed_cursor == 0

    execution = db_session.scalars(
        select(Execution)
    ).first()

    assert execution.status == "FAILED"

    assert execution.error_message is not None


# --------------------------------------------------
# Test 4: Task does not exist
# --------------------------------------------------

def test_worker_handles_missing_task(
    db_session,
    monkeypatch
):

    setup_worker_session(db_session, monkeypatch)

    result = processing.process_task.run(99999)

    assert result["status"] == "TASK_NOT_FOUND"


# --------------------------------------------------
# Test 5: Inactive event codes are ignored
# --------------------------------------------------

def test_worker_ignores_unregistered_event_codes(
    db_session,
    monkeypatch
):

    task = create_worker_data(db_session)

    setup_worker_session(db_session, monkeypatch)

    setup_successful_simulator(monkeypatch)

    result = processing.process_task.run(task.task_id)

    assert result["matching_events_stored"] == 1

    db_session.expire_all()

    events = db_session.scalars(
        select(ProcessedEvent)
    ).all()

    event_codes = [event.event_code for event in events]

    assert "TEMP_HIGH" in event_codes

    assert "NORMAL_OPERATION" not in event_codes

    assert "MOTOR_FAILURE" not in event_codes
