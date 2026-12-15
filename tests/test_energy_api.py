import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from adapters.memory import InMemoryEventRepository
from domain.entities import Measurement
from main import create_app

START = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
URL = "/api/telemetry/energy"
QUERY = {"start": "2026-12-01T00:00:00Z", "end": "2026-12-02T00:00:00Z", "interval": "1h"}


@pytest.fixture
def repo():
    return InMemoryEventRepository()


@pytest.fixture
def client(repo):
    return TestClient(create_app(repo))


def add(repo, device, minutes, watts):
    at = START + timedelta(minutes=minutes)
    repo.add_measurement(Measurement(str(uuid.uuid4()), device, "power", watts, "W", at))


def assert_problem(response, status):
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["status"] == status


def test_energy_per_device(repo, client):
    # hladilnik first, to check the response is sorted by deviceId
    add(repo, "hladilnik-1", 0, 600)
    add(repo, "hladilnik-1", 1, 0)
    add(repo, "grelnik-1", 0, 1200)
    add(repo, "grelnik-1", 1, 0)
    response = client.get(URL, params=QUERY)
    assert response.status_code == 200
    body = response.json()
    assert body["unit"] == "kWh"
    assert [d["deviceId"] for d in body["devices"]] == ["grelnik-1", "hladilnik-1"]
    grelnik = body["devices"][0]["points"]
    assert [p["t"] for p in grelnik] == ["2026-12-01T00:00:00Z"]
    assert grelnik[0]["value"] == pytest.approx(0.02)


def test_without_data_is_empty(client):
    response = client.get(URL, params=QUERY)
    assert response.status_code == 200
    assert response.json() == {"unit": "kWh", "devices": []}


def test_five_minutes_is_not_allowed(client):
    response = client.get(URL, params=QUERY | {"interval": "5m"})
    assert_problem(response, 400)
    assert response.json()["detail"] == "interval must be 1h or 1d"


def test_missing_interval(client):
    response = client.get(URL, params={"start": QUERY["start"], "end": QUERY["end"]})
    assert_problem(response, 400)
    assert response.json()["detail"].startswith("interval:")
