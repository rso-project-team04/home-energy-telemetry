from datetime import datetime, timedelta, timezone

import pytest

from domain.errors import InvalidQuery
from domain.series import check_range, parse_interval

START = datetime(2026, 12, 1, tzinfo=timezone.utc)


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
