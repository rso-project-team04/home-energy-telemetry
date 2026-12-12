from domain.entities import Measurement, StateChange
from domain.ports import EventRepository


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

