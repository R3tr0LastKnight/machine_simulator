from datetime import datetime, timezone, timedelta

from app.models import Machine, SimulatorEvent


def create_machine(db_session, machine_id="ETCH-TEST"):

    machine = Machine(
        machine_id=machine_id,
        last_generated_cursor=0
    )

    db_session.add(machine)
    db_session.commit()

    return machine


def create_simulator_events(
    db_session,
    machine_id,
    number_of_events
):

    now = datetime.now(timezone.utc)

    events = []

    for cursor in range(1, number_of_events + 1):

        event = SimulatorEvent(
            machine_id=machine_id,
            cursor=cursor,
            timestamp=now + timedelta(seconds=cursor),
            event_code="TEMP_HIGH"
        )

        events.append(event)

    db_session.add_all(events)
    db_session.commit()


def test_unknown_machine_returns_404(client):

    response = client.post(
        "/v1/simulator/download",
        json={
            "machine_id": "UNKNOWN-001",
            "last_processed_cursor": 0
        }
    )

    assert response.status_code == 404


def test_negative_cursor_returns_422(client):

    response = client.post(
        "/v1/simulator/download",
        json={
            "machine_id": "ETCH-TEST",
            "last_processed_cursor": -1
        }
    )

    assert response.status_code == 422


def test_no_new_events_returns_204(client, db_session):

    create_machine(db_session)

    response = client.post(
        "/v1/simulator/download",
        json={
            "machine_id": "ETCH-TEST",
            "last_processed_cursor": 0
        }
    )

    assert response.status_code == 204
    assert response.content == b""


def test_download_events(client, db_session):

    create_machine(db_session)

    create_simulator_events(
        db_session,
        "ETCH-TEST",
        10
    )

    response = client.post(
        "/v1/simulator/download",
        json={
            "machine_id": "ETCH-TEST",
            "last_processed_cursor": 0
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["machine_id"] == "ETCH-TEST"
    assert data["start_cursor"] == 1
    assert data["end_cursor"] == 10
    assert data["file_name"]


def test_download_only_new_events(client, db_session):

    create_machine(db_session)

    create_simulator_events(
        db_session,
        "ETCH-TEST",
        10
    )

    response = client.post(
        "/v1/simulator/download",
        json={
            "machine_id": "ETCH-TEST",
            "last_processed_cursor": 5
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["start_cursor"] == 6
    assert data["end_cursor"] == 10


def test_download_maximum_500_events(client, db_session):

    create_machine(db_session)

    create_simulator_events(
        db_session,
        "ETCH-TEST",
        501
    )

    response = client.post(
        "/v1/simulator/download",
        json={
            "machine_id": "ETCH-TEST",
            "last_processed_cursor": 0
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["start_cursor"] == 1
    assert data["end_cursor"] == 500

    # Request the remaining event.
    second_response = client.post(
        "/v1/simulator/download",
        json={
            "machine_id": "ETCH-TEST",
            "last_processed_cursor": 500
        }
    )

    assert second_response.status_code == 200

    second_data = second_response.json()

    assert second_data["start_cursor"] == 501
    assert second_data["end_cursor"] == 501