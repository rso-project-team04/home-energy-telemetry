import uuid
from datetime import datetime, timedelta, timezone

import pytest

from adapters.memory import InMemoryEventRepository
from domain.entities import Measurement
from domain.errors import InvalidQuery
from usecases.get_energy import GetEnergy

START = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)


@pytest.fixture
def repo():
    return InMemoryEventRepository()


@pytest.fixture
def get_energy(repo):
    return GetEnergy(repo)


def add(repo, minutes, watts, device="grelnik-1"):
    at = START + timedelta(minutes=minutes)
    repo.add_measurement(Measurement(str(uuid.uuid4()), device, "power", watts, "W", at))


def test_returns_energy_per_device(repo, get_energy):
    add(repo, 0, 1200)
    add(repo, 1, 0)
    add(repo, 0, 600, device="hladilnik-1")
    add(repo, 1, 0, device="hladilnik-1")
    energy = get_energy(START, START + DAY, "1h")
    assert set(energy) == {"grelnik-1", "hladilnik-1"}
    assert energy["grelnik-1"][0].t == START
    assert energy["grelnik-1"][0].value == pytest.approx(0.02)
    assert energy["hladilnik-1"][0].value == pytest.approx(0.01)


def test_sample_counts_at_most_two_minutes(repo, get_energy):
    add(repo, 0, 1200)
    add(repo, 30, 0)
    energy = get_energy(START, START + DAY, "1h")
    assert energy["grelnik-1"][0].value == pytest.approx(0.04)


@pytest.mark.parametrize("interval", ["5m", "2h"])
def test_only_hours_and_days_are_allowed(get_energy, interval):
    with pytest.raises(InvalidQuery):
        get_energy(START, START + HOUR, interval)


def test_hourly_period_is_limited(get_energy):
    with pytest.raises(InvalidQuery):
        get_energy(START, START + 32 * DAY, "1h")


def test_daily_interval_allows_a_year(get_energy):
    assert get_energy(START, START + 366 * DAY, "1d") == {}


def test_without_data_gives_empty_result(get_energy):
    assert get_energy(START, START + DAY, "1h") == {}
