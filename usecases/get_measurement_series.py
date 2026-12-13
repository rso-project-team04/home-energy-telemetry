from datetime import datetime

from domain.ports import EventRepository
from domain.series import Series, check_range, parse_interval


class GetMeasurementSeries:
    def __init__(self, repository: EventRepository):
        self.repository = repository

    def __call__(
        self, device_id: str, metric: str, start: datetime, end: datetime, interval: str
    ) -> Series:
        step, max_range = parse_interval(interval)
        check_range(start, end, max_range)

        # the query doesn't say the unit, so take it from the stored measurements
        latest = self.repository.latest_measurement(device_id, metric, end)
        if latest is None:
            return Series(unit=None, points=[])

        points = self.repository.measurement_averages(device_id, metric, start, end, step)
        return Series(unit=latest.unit, points=points)
