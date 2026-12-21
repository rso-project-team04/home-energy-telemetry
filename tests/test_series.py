from datetime import datetime, timedelta, timezone

import pytest

from domain.errors import InvalidQuery
from domain.series import Point, check_range, parse_interval, steps

START = datetime(2026, 12, 1, tzinfo=timezone.utc)


def at(hours, minutes=0):
   return START + timedelta(hours=hours, minutes=minutes)


def test_known_interval():
    step, max_range = parse_interval("1h")
    assert step == timedelta(hours=1)
    assert max_range == timedelta(days=31)


def test_unknown_interval():
    with pytest.raises(InvalidQuery):
        parse_interval("2h")


def test_valid_range():
    check_range(START, START + timedelta(days=1), timedelta(days=2))


@pytest.mark.parametrize("start, end", [
    (START, START),
    (START + timedelta(days=1), START),
    (START, START + timedelta(days=3)),
    (datetime(2026, 12, 1), datetime(2026, 12, 2)),
])
def test_invalid_range(start, end):
    with pytest.raises(InvalidQuery):
        check_range(start, end, timedelta(days=2))

def test_steps_start_with_value_from_before_start():
   assert steps(START, True, []) == [Point(START, True)]


def test_steps_drop_repeated_values():
   changes = [Point(at(10), True), Point(at(12), False),
              Point(at(12, 1), False), Point(at(15), True)]
   assert steps(START, True, changes) == [
       Point(START, True), Point(at(12), False), Point(at(15), True),
   ]


def test_steps_without_known_value_start_at_first_change():
   changes = [Point(at(10), False), Point(at(11), False)]
   assert steps(START, None, changes) == [Point(at(10), False)]


def test_change_at_start_replaces_value_from_before():
   assert steps(START, True, [Point(START, False)]) == [Point(START, False)]


def test_steps_without_any_data():
   assert steps(START, None, []) == []
