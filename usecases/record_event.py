from domain.entities import Measurement, StateChange
from domain.ports import EventRepository


class RecordEvent:
    def __init__(self, repository: EventRepository):
        self._repository = repository

    def __call__(self, event: Measurement | StateChange) -> bool:
        if isinstance(event, Measurement):
            return self._repository.add_measurement(event)
        return self._repository.add_state_change(event)
