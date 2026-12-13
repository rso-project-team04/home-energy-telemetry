from datetime import datetime, timedelta
from domain.entities import Measurement, StateChange
from domain.ports import EventRepository
from domain.series import Point


class InMemoryEventRepository(EventRepository):
    """For tests only; and when DATABASE_URL is not set. Data lsot on restart"""
    def __init__(self):
        self.measurements: dict[str, Measurement] = {}
        self.state_changes: dict[str, StateChange] = {}

    def add_measurement(self, measurement: Measurement) -> bool:
        if measurement.event_id in self.measurements:
            return False
        self.measurements[measurement.event_id] = measurement
        return True

    def add_state_change(self, change: StateChange) -> bool:
        if change.event_id in self.state_changes:
            return False
        self.state_changes[change.event_id] = change
        return True

    def is_available(self) -> bool:
        return True


    def _measurements_of(self, device_id: str, metric: str) -> list[Measurement]:
        return [m for m in self.measurements.values()
                if m.device_id == device_id and m.metric == metric]

    def latest_measurement(self, device_id: str, metric: str,
                           before: datetime) -> Measurement | None:
        earlier = [m for m in self._measurements_of(device_id, metric)
                   if m.measured_at < before]
        return max(earlier, key=lambda m: m.measured_at, default=None)

    def measurement_averages(self, device_id: str, metric: str, start: datetime,
                             end: datetime, step: timedelta) -> list[Point]:
        """average of numerical measurements inside intervals from including start to end"""
        buckets: dict[datetime, list[float]] = {}
        for m in self._measurements_of(device_id, metric):
            if start <= m.measured_at < end and not m.is_boolean:
                bucket = start + (m.measured_at - start) // step * step
                buckets.setdefault(bucket, []).append(m.value)
        return [Point(t, sum(values) / len(values))
                for t, values in sorted(buckets.items())]
