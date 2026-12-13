import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from adapters.memory import InMemoryEventRepository
from domain.entities import Measurement
from main import create_app

START = datetime(2026, 12, 1, 17, 0, tzinfo=timezone.utc)
URL = "/api/telemetry/devices/grelnik-1/metrics/power"
QUERY = {"start": "2026-12-01T17:00:00Z", "end": "2026-12-01T19:00:00Z", "interval": "1h"}


@pytest.fixture
def repo():
    return InMemoryEventRepository()


@pytest.fixture
def client(repo):
    return TestClient(create_app(repo))


def add(repo, minutes, value):
    at = START + timedelta(minutes=minutes)
    repo.add_measurement(Measurement(str(uuid.uuid4()), "grelnik-1", "power", value, "W", at))


def assert_problem(response, status):
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["status"] == status


def test_returns_series(repo, client):
    add(repo, 10, 0)
    add(repo, 40, 100)
    add(repo, 80, 1850)
    response = client.get(URL, params=QUERY)
    assert response.status_code == 200
    assert response.json() == {
        "unit": "W",
        "points": [
            {"t": "2026-12-01T17:00:00Z", "value": 50},
            {"t": "2026-12-01T18:00:00Z", "value": 1850},
        ],
    }


def test_device_without_data_is_empty(client):
    response = client.get("/api/telemetry/devices/neznana/metrics/power", params=QUERY)
    assert response.status_code == 200
    assert response.json() == {"unit": None, "points": []}


def test_unknown_interval(client):
    response = client.get(URL, params=QUERY | {"interval": "2h"})
    assert_problem(response, 400)
    assert response.json()["detail"] == "interval must be 5m, 1h or 1d"


def test_too_long_period(client):
    response = client.get(URL, params=QUERY | {"interval": "5m", "end": "2026-12-10T00:00:00Z"})
    assert_problem(response, 400)


def test_time_without_timezone(client):
    response = client.get(URL, params=QUERY | {"start": "2026-12-01T17:00:00"})
    assert_problem(response, 400)


def test_missing_parameter(client):
    response = client.get(URL, params={"end": QUERY["end"], "interval": "1h"})
    assert_problem(response, 400)
    assert response.json()["detail"].startswith("start:")


def test_unknown_path_is_problem(client):
    assert_problem(client.get("/api/telemetry/nekaj"), 404)
