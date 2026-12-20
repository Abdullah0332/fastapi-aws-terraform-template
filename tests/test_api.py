import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import MAX_MAGNITUDE, MAX_VALUES, create_app


def make_client() -> TestClient:
    settings = Settings(version="abc123", environment="test", log_level="INFO")
    return TestClient(create_app(settings))


@pytest.fixture
def client():
    return make_client()


def request_logs(capsys) -> list[dict]:
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    # The test client's HTTP library logs through the root logger as well.
    return [record for record in records if record["logger"] == "app.request"]


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_version_comes_from_settings(client):
    response = client.get("/version")

    assert response.status_code == 200
    assert response.json() == {"version": "abc123", "environment": "test"}


def test_settings_are_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("APP_VERSION", "deadbeef")
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("LOG_LEVEL", "warning")

    assert Settings.from_env() == Settings(
        version="deadbeef", environment="staging", log_level="WARNING"
    )


def test_summary(client):
    response = client.post("/v1/summary", json={"values": [1, 2, 3, 4]})

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 4
    assert body["mean"] == 2.5
    assert body["median"] == 2.5
    assert body["minimum"] == 1
    assert body["maximum"] == 4
    assert body["stdev"] == pytest.approx(1.29099, abs=1e-5)


def test_summary_of_one_value_returns_null_stdev(client):
    response = client.post("/v1/summary", json={"values": [7]})

    assert response.status_code == 200
    assert response.json()["stdev"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"values": []},
        {"values": ["a"]},
        {"values": [MAX_MAGNITUDE * 10]},
        {"values": [0] * (MAX_VALUES + 1)},
    ],
    ids=["missing", "empty", "not-a-number", "too-large", "too-many"],
)
def test_summary_rejects_invalid_input(client, payload):
    assert client.post("/v1/summary", json=payload).status_code == 422


def test_summary_at_the_limits_is_valid_json(client):
    response = client.post("/v1/summary", json={"values": [MAX_MAGNITUDE, -MAX_MAGNITUDE] * 5000})

    assert response.status_code == 200
    assert response.json()["mean"] == 0


def test_requests_are_logged_as_json(capsys):
    # Built here, not in a fixture: create_app() binds the log handler to sys.stdout,
    # and capsys only replaces sys.stdout for the test body.
    make_client().post("/v1/summary", json={"values": [1, 2]})

    (record,) = request_logs(capsys)
    assert record["message"] == "request"
    assert record["level"] == "INFO"
    assert record["method"] == "POST"
    assert record["path"] == "/v1/summary"
    assert record["status"] == 200
    assert record["duration_ms"] >= 0


def test_health_checks_are_not_logged(capsys):
    client = make_client()
    client.get("/health")
    client.get("/version")

    assert [record["path"] for record in request_logs(capsys)] == ["/version"]
