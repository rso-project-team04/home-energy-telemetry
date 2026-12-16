from dataclasses import dataclass
from datetime import datetime, timedelta

from .entities import Value
from .errors import InvalidQuery

# longest period allowed for each interval
INTERVALS = {
    "5m": (timedelta(minutes=5), timedelta(days=2)),
    "1h": (timedelta(hours=1), timedelta(days=31)),
    "1d": (timedelta(days=1), timedelta(days=366)),
}
MAX_RANGE_WITHOUT_INTERVAL = timedelta(days=31)
# power is sent at least every minute, so a sample older than this means data is missing
MAX_POWER_GAP = timedelta(minutes=2)

@dataclass(frozen=True)
class Point:
    t: datetime
    value: Value


@dataclass(frozen=True)
class Series:
    unit: str | None
    points: list[Point]


def check_range(start: datetime, end: datetime, max_range: timedelta) -> None:
    if start.tzinfo is None or end.tzinfo is None:
        raise InvalidQuery("start and end need a timezone")
    if start >= end:
        raise InvalidQuery("start must be before end")
    if end - start > max_range:
        raise InvalidQuery(f"period can be at most {max_range.days} days")


def parse_interval(name: str) -> tuple[timedelta, timedelta]:
    try:
        return INTERVALS[name]
    except KeyError:
        raise InvalidQuery("interval must be 5m, 1h or 1d") from None


def steps(start: datetime, initial: Value | None, changes: list[Point]) -> list[Point]:
   """Value at `start` (if known), then only the points where the value changes."""
   points = [] if initial is None else [Point(start, initial)]
   for p in changes:
      if points and p.value == points[-1].value:
         continue  # same value again (contact is resent every minute), not a new step
      if points and p.t == points[-1].t:
         points[-1] = p  # a change exactly at start replaces the value from before start
      else:
         points.append(p)
   return points
