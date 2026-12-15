import uuid
from datetime import datetime, timedelta, timezone

import pytest

from adapters.memory import InMemoryEventRepository
from domain.entities import StateChange
from domain.errors import InvalidQuery
from domain.series import Point, Series
from usecases.get_state_series import GetStateSeries

START = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
DAY = timedelta(days=1)


@pytest.fixture
def repo():
    return InMemoryEventRepository()


@pytest.fixture
def get_series(repo):
    return GetStateSeries(repo)


def switch(repo, hours, on):
    at = START + timedelta(hours=hours)
    repo.add_state_change(StateChange(str(uuid.uuid4()), "grelnik-1", "on", on, None, "user", at))


def test_state_gives_steps(repo, get_series):
    switch(repo, -4, True)
    switch(repo, 8, False)
    switch(repo, 18, True)
    assert get_series("grelnik-1", "on", START, START + DAY) == Series(
        unit=None,
        points=[Point(START, True), Point(START + timedelta(hours=8), False),
                Point(START + timedelta(hours=18), True)],
    )


def test_state_unchanged_in_period_keeps_value_from_before(repo, get_series):
    switch(repo, -4, True)
    assert get_series("grelnik-1", "on", START, START + DAY).points == [Point(START, True)]


def test_state_without_value_before_start(repo, get_series):
    switch(repo, 8, True)
    assert get_series("grelnik-1", "on", START, START + DAY).points == [
        Point(START + timedelta(hours=8), True),
    ]


def test_unknown_device_gives_empty_series(get_series):
    assert get_series("grelnik-1", "on", START, START + DAY) == Series(None, [])


def test_too_long_period_is_rejected(get_series):
    with pytest.raises(InvalidQuery):
        get_series("grelnik-1", "on", START, START + 32 * DAY)
