from datetime import datetime, timezone, timedelta

from app.models import Machine, Task


def create_test_machine(db_session):
    machine = Machine(
        machine_id="ETCH-TEST",
        last_generated_cursor=0
    )

    db_session.add(machine)
    db_session.commit()

    return machine


def create_task_payload():
    now = datetime.now(timezone.utc)

    return {
        "machine_id": "ETCH-TEST",
        "start_at": (now + timedelta(minutes=1)).isoformat(),
        "stop_at": (now + timedelta(hours=2)).isoformat(),
        "interval_minutes": 5
    }


def test_create_task(client, db_session):
    create_test_machine(db_session)

    response = client.post(
        "/v1/tasks",
        json=create_task_payload()
    )

    assert response.status_code in (200, 201)

    data = response.json()

    assert data["machine_id"] == "ETCH-TEST"
    assert data["status"] == "ACTIVE"
    assert data["interval_minutes"] == 5
    assert data["last_processed_cursor"] == 0


def test_task_requires_timezone(client, db_session):
    create_test_machine(db_session)

    now = datetime.now(timezone.utc)

    payload = {
        "machine_id": "ETCH-TEST",
        "start_at": now.replace(tzinfo=None).isoformat(),
        "stop_at": (now + timedelta(hours=1)).replace(
            tzinfo=None
        ).isoformat(),
        "interval_minutes": 5
    }

    response = client.post(
        "/v1/tasks",
        json=payload
    )

    assert response.status_code == 422


def test_stop_time_must_be_after_start_time(client, db_session):
    create_test_machine(db_session)

    now = datetime.now(timezone.utc)

    payload = {
        "machine_id": "ETCH-TEST",
        "start_at": now.isoformat(),
        "stop_at": (now - timedelta(hours=1)).isoformat(),
        "interval_minutes": 5
    }

    response = client.post(
        "/v1/tasks",
        json=payload
    )

    assert response.status_code == 422


def test_interval_must_be_positive(client, db_session):
    create_test_machine(db_session)

    payload = create_task_payload()
    payload["interval_minutes"] = 0

    response = client.post(
        "/v1/tasks",
        json=payload
    )

    assert response.status_code == 422


def test_pause_task(client, db_session):
    create_test_machine(db_session)

    create_response = client.post(
        "/v1/tasks",
        json=create_task_payload()
    )

    task_id = create_response.json()["task_id"]

    pause_response = client.patch(
        f"/v1/tasks/{task_id}/pause"
    )

    assert pause_response.status_code == 200

    db_session.expire_all()
    task = db_session.get(Task, task_id)

    assert task.status == "PAUSED"


def test_resume_task_preserves_cursor(client, db_session):
    create_test_machine(db_session)

    create_response = client.post(
        "/v1/tasks",
        json=create_task_payload()
    )

    task_id = create_response.json()["task_id"]

    # Simulate a task that has already processed events.
    task = db_session.get(Task, task_id)
    task.last_processed_cursor = 42
    db_session.commit()

    # Pause the task.
    pause_response = client.patch(
        f"/v1/tasks/{task_id}/pause"
    )

    assert pause_response.status_code == 200

    # Resume the task.
    resume_response = client.patch(
        f"/v1/tasks/{task_id}/resume"
    )

    assert resume_response.status_code == 200

    db_session.expire_all()
    task = db_session.get(Task, task_id)

    assert task.status == "ACTIVE"
    assert task.last_processed_cursor == 42


def test_delete_task_is_soft_delete(client, db_session):
    create_test_machine(db_session)

    create_response = client.post(
        "/v1/tasks",
        json=create_task_payload()
    )

    task_id = create_response.json()["task_id"]

    delete_response = client.delete(
        f"/v1/tasks/{task_id}"
    )

    assert delete_response.status_code in (200, 204)

    db_session.expire_all()
    task = db_session.get(Task, task_id)

    # The record should still exist.
    assert task is not None

    # But its status should be DELETED.
    assert task.status == "DELETED"