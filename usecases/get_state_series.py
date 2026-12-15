from datetime import datetime

from domain.ports import EventRepository
from domain.series import MAX_RANGE_WITHOUT_INTERVAL, Series, check_range, steps


class GetStateSeries:
    def __init__(self, repository: EventRepository):
        self.repository = repository

    def __call__(
        self, device_id: str, attribute: str, start: datetime, end: datetime
    ) -> Series:
        """graph of state changes; no interval as states are always shown as steps"""
        check_range(start, end, MAX_RANGE_WITHOUT_INTERVAL) #max 31 days, checks start before end etc.

        # the query doesnt say the unit, so take it from the stored changes
        latest = self.repository.latest_state_change(device_id, attribute, end)
        if latest is None:
            return Series(unit=None, points=[])

        before = self.repository.latest_state_change(device_id, attribute, start)
        initial = before.value if before is not None else None
        changes = self.repository.state_points(device_id, attribute, start, end)
        return Series(unit=latest.unit, points=steps(start, initial, changes))
