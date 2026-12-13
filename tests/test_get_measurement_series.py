import uuid
from datetime import datetime, timedelta, timezone

import pytest

from adapters.memory import InMemoryEventRepository
from domain.entities import Measurement
from domain.errors import InvalidQuery
from domain.series import Point, Series
from usecases.get_measurement_series import GetMeasurementSeries

START = datetime(2026, 12, 1, 17, 0, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)


@pytest.fixture
def repo():
    return InMemoryEventRepository()


@pytest.fixture
def get_series(repo):
    return GetMeasurementSeries(repo)


def add(repo, minutes, value, unit="W"):
    at = START + timedelta(minutes=minutes)
    repo.add_measurement(Measurement(str(uuid.uuid4()), "grelnik-1", "power", value, unit, at))


def test_returns_averages_with_unit(repo, get_series):
    add(repo, 10, 0)
    add(repo, 40, 100)
    add(repo, 80, 1850)
    assert get_series("grelnik-1", "power", START, START + 2 * HOUR, "1h") == Series(
        unit="W", points=[Point(START, 50), Point(START + HOUR, 1850)]
    )


def test_unit_is_known_without_points_in_period(repo, get_series):
    add(repo, -30, 100)
    assert get_series("grelnik-1", "power", START, START + HOUR, "1h") == Series("W", [])


def test_device_without_measurements_gives_empty_series(get_series):
    assert get_series("grelnik-1", "power", START, START + HOUR, "1h") == Series(None, [])


def test_unknown_interval_is_rejected(get_series):
    with pytest.raises(InvalidQuery):
        get_series("grelnik-1", "power", START, START + HOUR, "2h")


def test_too_long_period_is_rejected(get_series):
    with pytest.raises(InvalidQuery):
        get_series("grelnik-1", "power", START, START + timedelta(days=3), "5m")
