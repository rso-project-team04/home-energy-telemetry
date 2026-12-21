from datetime import datetime, timezone
from adapters.memory import InMemoryEventRepository
from domain.entities import Measurement, StateChange

T = datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc)


def test_duplicate_measurement_is_ignored():
    repo = InMemoryEventRepository()
    m = Measurement("e1", "grelnik-1", "power", 1850, "W", T)
    assert repo.add_measurement(m) is True
    assert repo.add_measurement(m) is False
    assert len(repo.measurements) == 1


def test_duplicate_state_change_is_ignored():
    repo = InMemoryEventRepository()
    s = StateChange("e2", "grelnik-1", "on", True, None, "user", T)
    assert repo.add_state_change(s) is True
    assert repo.add_state_change(s) is False
