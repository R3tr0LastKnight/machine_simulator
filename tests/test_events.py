from datetime import datetime, timezone, timedelta

from app.models import Machine, ProcessedEvent


def create_test_events(db_session):

    machine = Machine(
        machine_id="ETCH-TEST",
        last_generated_cursor=3
    )

    db_session.add(machine)
    db_session.flush()

    now = datetime.now(timezone.utc)

    events = [
        ProcessedEvent(
            machine_id="ETCH-TEST",
            cursor=1,
            timestamp=now - timedelta(minutes=10),
            event_code="TEMP_HIGH",
            severity="WARNING"
        ),
        ProcessedEvent(
            machine_id="ETCH-TEST",
            cursor=2,
            timestamp=now - timedelta(minutes=5),
            event_code="MOTOR_FAILURE",
            severity="CRITICAL"
        ),
        ProcessedEvent(
            machine_id="ETCH-TEST",
            cursor=3,
            timestamp=now,
            event_code="MOTOR_FAILURE",
            severity="CRITICAL"
        )
    ]

    db_session.add_all(events)
    db_session.commit()


def test_get_all_events(client, db_session):

    create_test_events(db_session)

    response = client.get("/v1/events")

    assert response.status_code == 200

    data = response.json()

    assert data["total_count"] == 3
    assert len(data["items"]) == 3


def test_filter_events_by_severity(client, db_session):

    create_test_events(db_session)

    response = client.get(
        "/v1/events",
        params={"severity": "CRITICAL"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_count"] == 2

    for event in data["items"]:
        assert event["severity"] == "CRITICAL"


def test_filter_events_by_event_code(client, db_session):

    create_test_events(db_session)

    response = client.get(
        "/v1/events",
        params={"event_code": "MOTOR_FAILURE"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_count"] == 2

    for event in data["items"]:
        assert event["event_code"] == "MOTOR_FAILURE"


def test_events_pagination(client, db_session):

    create_test_events(db_session)

    response = client.get(
        "/v1/events",
        params={
            "page": 1,
            "page_size": 2
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_count"] == 3
    assert len(data["items"]) == 2
    assert data["page"] == 1
    assert data["page_size"] == 2


def test_invalid_page_number(client):

    response = client.get(
        "/v1/events",
        params={"page": 0}
    )

    assert response.status_code == 422


def test_invalid_page_size(client):

    response = client.get(
        "/v1/events",
        params={"page_size": 101}
    )

    assert response.status_code == 422


def test_invalid_time_range(client):

    now = datetime.now(timezone.utc)

    response = client.get(
        "/v1/events",
        params={
            "start_time": now.isoformat(),
            "end_time": (now - timedelta(days=1)).isoformat()
        }
    )

    assert response.status_code == 422