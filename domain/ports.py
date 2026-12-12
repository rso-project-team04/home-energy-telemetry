from abc import ABC, abstractmethod

from .entities import Measurement, StateChange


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
