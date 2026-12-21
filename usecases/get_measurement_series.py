from datetime import datetime
from domain.errors import InvalidQuery
from domain.ports import EventRepository
from domain.series import MAX_RANGE_WITHOUT_INTERVAL, Series, check_range, parse_interval, steps


class GetMeasurementSeries:
    def __init__(self, repository: EventRepository):
        self.repository = repository

    def __call__(
        self, device_id: str, metric: str, start: datetime, end: datetime,
        interval: str | None = None,
    ) -> Series:
        if interval is not None:
            step, max_range = parse_interval(interval)
        else:
            step, max_range = None, MAX_RANGE_WITHOUT_INTERVAL
        check_range(start, end, max_range)

        # the query doesnt say the unit, so take it from the stored measurements
        latest = self.repository.latest_measurement(device_id, metric, end)
        if latest is None:
            return Series(unit=None, points=[])

        if latest.is_boolean:
            # yes/no values cant be averaged, so interval is ignored and they are drawn as steps
            check_range(start, end, MAX_RANGE_WITHOUT_INTERVAL)
            before = self.repository.latest_measurement(device_id, metric, start)
            initial = before.value if before is not None else None
            changes = self.repository.measurement_points(device_id, metric, start, end)
            return Series(unit=latest.unit, points=steps(start, initial, changes))

        if step is None:
            raise InvalidQuery("interval is required for numeric metrics")
        points = self.repository.measurement_averages(device_id, metric, start, end, step)
        return Series(unit=latest.unit, points=points)
