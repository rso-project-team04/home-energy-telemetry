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

    @abstractmethod
    def measurement_points(self, device_id: str, metric: str, start: datetime,
                           end: datetime) -> list[Point]:
        """Every measurement with start <= t < end, oldest first."""

    @abstractmethod
    def latest_state_change(self, device_id: str, attribute: str,
                            before: datetime) -> StateChange | None:
        """Newest state change strictly before `before`, or None."""

    @abstractmethod
    def state_points(self, device_id: str, attribute: str, start: datetime,
                     end: datetime) -> list[Point]:
        """Every state change with start <= t < end, oldest first."""

    @abstractmethod
    def energy(self, start: datetime, end: datetime, step: timedelta,
               max_gap: timedelta) -> dict[str, list[Point]]:
        """kWh per device and interval, from `power` measurements.
        Each measurement counts until the next one of the same device, but for
        at most `max_gap`. Intervals are counted from `start`; intervals
        without measurements are left out."""
