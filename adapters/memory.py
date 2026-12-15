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


    def measurement_points(self, device_id: str, metric: str, start: datetime,
                           end: datetime) -> list[Point]:
        inside = [m for m in self._measurements_of(device_id, metric)
                  if start <= m.measured_at < end]
        # events can arrive out of order (redelivery), so sort by time, not insertion
        inside.sort(key=lambda m: m.measured_at)
        return [Point(m.measured_at, m.value) for m in inside]

    def _changes_of(self, device_id: str, attribute: str) -> list[StateChange]:
        return [c for c in self.state_changes.values()
                if c.device_id == device_id and c.attribute == attribute]

    def latest_state_change(self, device_id: str, attribute: str,
                            before: datetime) -> StateChange | None:
        earlier = [c for c in self._changes_of(device_id, attribute)
                   if c.occurred_at < before]
        return max(earlier, key=lambda c: c.occurred_at, default=None)

    def state_points(self, device_id: str, attribute: str, start: datetime,
                     end: datetime) -> list[Point]:
        inside = [c for c in self._changes_of(device_id, attribute)
                  if start <= c.occurred_at < end]
        inside.sort(key=lambda c: c.occurred_at)
        return [Point(c.occurred_at, c.value) for c in inside]


    def energy(self, start: datetime, end: datetime, step: timedelta,
               max_gap: timedelta) -> dict[str, list[Point]]:
        by_device: dict[str, list[Measurement]] = {}
        for m in self.measurements.values():
            # a measurement shortly before start still counts into the period
            if m.metric == "power" and not m.is_boolean and start - max_gap < m.measured_at < end:
                by_device.setdefault(m.device_id, []).append(m)

        result = {}
        for device_id, samples in by_device.items():
            samples.sort(key=lambda m: m.measured_at)
            buckets: dict[datetime, float] = {}
            for m, following in zip(samples, samples[1:] + [None]):
                until = m.measured_at + max_gap
                if following is not None:
                    until = min(until, following.measured_at)
                a, b = max(m.measured_at, start), min(until, end)
                while a < b:
                    bucket = start + (a - start) // step * step
                    piece_end = min(b, bucket + step)
                    # W * s = J, and 1 kWh = 3 600 000 J
                    kwh = m.value * (piece_end - a).total_seconds() / 3_600_000
                    buckets[bucket] = buckets.get(bucket, 0.0) + kwh
                    a = piece_end
            if buckets:
                result[device_id] = [Point(t, kwh) for t, kwh in sorted(buckets.items())]
        return result
