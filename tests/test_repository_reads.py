import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from adapters.memory import InMemoryEventRepository
from domain.entities import Measurement
from domain.series import Point

DSN = os.getenv("TEST_DATABASE_URL")
START = datetime(2026, 12, 1, 17, 0, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)


@pytest.fixture(params=["memory", "postgres"])
def repo(request):
    if request.param == "memory":
        yield InMemoryEventRepository()
        return
    if not DSN:
        pytest.skip("TEST_DATABASE_URL not set")
    from adapters.postgres import PostgresEventRepository

    r = PostgresEventRepository(DSN)
    r.ensure_schema()
    yield r
    r.close()


@pytest.fixture
def device():
    # fresh id per test, so rows left in the database by earlier runs don't interfere
    return f"test-{uuid.uuid4().hex[:8]}"


def add(repo, device, minutes, value, metric="power", unit="W"):
    at = START + timedelta(minutes=minutes)
    repo.add_measurement(Measurement(str(uuid.uuid4()), device, metric, value, unit, at))


def test_latest_measurement_is_strictly_before(repo, device):
    add(repo, device, 10, 100)
    add(repo, device, 40, 200)
    add(repo, device, 80, 300)
    assert repo.latest_measurement(device, "power", START + HOUR).value == 200
    assert repo.latest_measurement(device, "power", START + timedelta(minutes=40)).value == 100


def test_latest_measurement_of_unknown_device(repo, device):
    assert repo.latest_measurement(device, "power", START + HOUR) is None


def test_latest_measurement_keeps_boolean(repo, device):
    add(repo, device, 10, False, metric="contact", unit=None)
    latest = repo.latest_measurement(device, "contact", START + HOUR)
    assert latest.value is False
    assert latest.is_boolean


def test_averages_per_interval(repo, device):
    add(repo, device, 10, 0)
    add(repo, device, 40, 100)
    add(repo, device, 80, 1850)
    assert repo.measurement_averages(device, "power", START, START + 2 * HOUR, HOUR) == [
        Point(START, 50),
        Point(START + HOUR, 1850),
    ]


def test_intervals_without_measurements_are_left_out(repo, device):
    add(repo, device, 10, 100)
    add(repo, device, 130, 300)
    points = repo.measurement_averages(device, "power", START, START + 3 * HOUR, HOUR)
    assert [p.t for p in points] == [START, START + 2 * HOUR]


def test_measurements_outside_period_are_ignored(repo, device):
    add(repo, device, -10, 999)
    add(repo, device, 30, 100)
    add(repo, device, 60, 999)
    assert repo.measurement_averages(device, "power", START, START + HOUR, HOUR) == [
        Point(START, 100),
    ]


def test_intervals_are_counted_from_start(repo, device):
    add(repo, device, 70, 100)
    start = START + timedelta(minutes=30)
    points = repo.measurement_averages(device, "power", start, start + 2 * HOUR, HOUR)
    assert points == [Point(start, 100)]
