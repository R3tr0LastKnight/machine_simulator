def test_create_event_code(client):
    response = client.post(
        "/v1/event-codes",
        json={
            "event_code": "TEMP_HIGH",
            "event_description": "Temperature exceeded threshold",
            "severity": "WARNING"
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["event_code"] == "TEMP_HIGH"
    assert data["severity"] == "WARNING"
    assert data["is_active"] is True


def test_event_code_normalization(client):
    response = client.post(
        "/v1/event-codes",
        json={
            "event_code": "  motor_failure  ",
            "severity": "CRITICAL"
        }
    )

    assert response.status_code == 201
    assert response.json()["event_code"] == "MOTOR_FAILURE"


def test_duplicate_event_code(client):
    payload = {
        "event_code": "TEMP_HIGH",
        "severity": "WARNING"
    }

    first = client.post("/v1/event-codes", json=payload)
    second = client.post("/v1/event-codes", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409


def test_get_active_event_codes(client):
    client.post(
        "/v1/event-codes",
        json={
            "event_code": "TEMP_HIGH",
            "severity": "WARNING"
        }
    )

    response = client.get("/v1/event-codes")

    assert response.status_code == 200

    codes = response.json()

    assert any(
        code["event_code"] == "TEMP_HIGH"
        for code in codes
    )


def test_deactivate_event_code(client):
    create_response = client.post(
        "/v1/event-codes",
        json={
            "event_code": "MOTOR_FAILURE",
            "severity": "CRITICAL"
        }
    )

    assert create_response.status_code == 201

    delete_response = client.delete(
        "/v1/event-codes/MOTOR_FAILURE"
    )

    assert delete_response.status_code == 204

    list_response = client.get("/v1/event-codes")

    assert not any(
        code["event_code"] == "MOTOR_FAILURE"
        for code in list_response.json()
    )


def test_re_register_deactivated_event_code(client):
    first = client.post(
        "/v1/event-codes",
        json={
            "event_code": "TEMP_HIGH",
            "severity": "WARNING"
        }
    )

    assert first.status_code == 201

    delete_response = client.delete(
        "/v1/event-codes/TEMP_HIGH"
    )

    assert delete_response.status_code == 204

    second = client.post(
        "/v1/event-codes",
        json={
            "event_code": "TEMP_HIGH",
            "severity": "CRITICAL"
        }
    )

    assert second.status_code == 201
    assert second.json()["event_code"] == "TEMP_HIGH"
    assert second.json()["severity"] == "CRITICAL"
    assert second.json()["is_active"] is True