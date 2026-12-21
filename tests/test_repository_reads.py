import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from adapters.memory import InMemoryEventRepository
from domain.entities import Measurement, StateChange
from domain.series import Point

DSN = os.getenv("TEST_DATABASE_URL")
START = datetime(2026, 12, 1, 17, 0, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)
MINUTE = timedelta(minutes=1)
MAX_GAP = 2 * MINUTE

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


def add_change(repo, device, minutes, value, attribute="on", unit=None, trigger="user"):
    at = START + timedelta(minutes=minutes)
    repo.add_state_change(
        StateChange(str(uuid.uuid4()), device, attribute, value, unit, trigger, at))


def kwh(watts, minutes):
    return watts * minutes * 60 / 3_600_000


def energy_of(repo, device, end=START + HOUR, step=HOUR):
    # energy() returns every device, and the test database also holds other tests' devices
    points = repo.energy(START, end, step, MAX_GAP).get(device, [])
    return {p.t: p.value for p in points}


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


def test_measurement_points_are_sorted_and_inside_period(repo, device):
    # added out of order, like a redelivered event
    add(repo, device, 40, True, metric="contact", unit=None)
    add(repo, device, 10, False, metric="contact", unit=None)
    add(repo, device, -5, True, metric="contact", unit=None)
    add(repo, device, 60, True, metric="contact", unit=None)
    points = repo.measurement_points(device, "contact", START, START + HOUR)
    assert points == [Point(START + 10 * MINUTE, False), Point(START + 40 * MINUTE, True)]
    # False == 0 in Python, so equality alone wouldn't catch a lost boolean
    assert points[0].value is False


def test_latest_state_change_is_strictly_before(repo, device):
    add_change(repo, device, 10, True)
    add_change(repo, device, 40, False, trigger="automation")
    latest = repo.latest_state_change(device, "on", START + HOUR)
    assert latest.value is False
    assert latest.trigger == "automation"
    assert repo.latest_state_change(device, "on", START + 40 * MINUTE).value is True


def test_latest_state_change_of_unknown_device(repo, device):
    assert repo.latest_state_change(device, "on", START + HOUR) is None


def test_state_points_are_sorted_and_inside_period(repo, device):
    add_change(repo, device, 40, True)
    add_change(repo, device, 10, False)
    add_change(repo, device, -5, True)
    add_change(repo, device, 60, False)
    points = repo.state_points(device, "on", START, START + HOUR)
    assert points == [Point(START + 10 * MINUTE, False), Point(START + 40 * MINUTE, True)]
    assert points[0].value is False


def test_energy_counts_each_sample_until_the_next(repo, device):
    add(repo, device, 0, 1200)
    add(repo, device, 1, 600)
    add(repo, device, 2, 0)
    assert energy_of(repo, device) == pytest.approx({START: kwh(1200, 1) + kwh(600, 1)})


def test_energy_sample_counts_at_most_max_gap(repo, device):
    add(repo, device, 0, 1200)
    add(repo, device, 30, 0)
    assert energy_of(repo, device) == pytest.approx({START: kwh(1200, 2)})


def test_energy_is_split_at_interval_boundary(repo, device):
    add(repo, device, 59, 1200)
    add(repo, device, 61, 0)
    assert energy_of(repo, device, end=START + 2 * HOUR) == pytest.approx({
        START: kwh(1200, 1),
        START + HOUR: kwh(1200, 1),
    })


def test_energy_counts_sample_from_before_start(repo, device):
    add(repo, device, -1, 1200)
    add(repo, device, 1, 0)
    assert energy_of(repo, device) == pytest.approx({START: kwh(1200, 1)})


def test_energy_stops_at_end(repo, device):
    add(repo, device, 59, 1200)
    assert energy_of(repo, device) == pytest.approx({START: kwh(1200, 1)})


def test_energy_with_zero_power_is_zero_not_missing(repo, device):
    add(repo, device, 0, 0)
    add(repo, device, 1, 0)
    assert energy_of(repo, device) == {START: 0}


def test_energy_ignores_other_metrics_and_unknown_devices(repo, device):
    add(repo, device, 0, 21, metric="temperature", unit="°C")
    assert energy_of(repo, device) == {}


def test_energy_is_per_device(repo, device):
    other = f"{device}-b"
    add(repo, device, 0, 1200)
    add(repo, other, 0, 600)
    add(repo, device, 1, 0)
    add(repo, other, 1, 0)
    assert energy_of(repo, device) == pytest.approx({START: kwh(1200, 1)})
    assert energy_of(repo, other) == pytest.approx({START: kwh(600, 1)})


def test_hours_add_up_to_the_day(repo, device):
    for minute in range(50, 130):
        add(repo, device, minute, 1000 + minute)
    day = START + timedelta(days=1)
    hours = energy_of(repo, device, end=day, step=HOUR)
    whole_day = energy_of(repo, device, end=day, step=timedelta(days=1))
    assert sum(hours.values()) == pytest.approx(whole_day[START])
