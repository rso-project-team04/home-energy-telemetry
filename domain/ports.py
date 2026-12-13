from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from .entities import Measurement, StateChange
from .series import Point


class EventRepository(ABC):
    @abstractmethod
    def add_measurement(self, measurement: Measurement) -> bool:
        """Returns False if an event with the same id is already stored."""

    @abstractmethod
    def add_state_change(self, change: StateChange) -> bool:
        """Returns False if an event with the same id is already stored."""

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @abstractmethod
    def latest_measurement(self, device_id: str, metric: str,
                           before: datetime) -> Measurement | None:
        """Newest measurement taken strictly before `before`, or None."""

    @abstractmethod
    def measurement_averages(self, device_id: str, metric: str, start: datetime,
                             end: datetime, step: timedelta) -> list[Point]:
        """Average value per interval. Intervals are counted from `start`;
        intervals without measurements are left out."""
