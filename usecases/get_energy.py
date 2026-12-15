from datetime import datetime

from domain.errors import InvalidQuery
from domain.ports import EventRepository
from domain.series import MAX_POWER_GAP, Point, check_range, parse_interval

# the contract allows only these for energy
ENERGY_INTERVALS = ("1h", "1d")


class GetEnergy:
    def __init__(self, repository: EventRepository):
        self.repository = repository

    def __call__(
        self, start: datetime, end: datetime, interval: str
    ) -> dict[str, list[Point]]:
        if interval not in ENERGY_INTERVALS:
            raise InvalidQuery("interval must be 1h or 1d")
        step, max_range = parse_interval(interval)
        check_range(start, end, max_range)
        return self.repository.energy(start, end, step, MAX_POWER_GAP)
