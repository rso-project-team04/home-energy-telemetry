from datetime import datetime, timezone

from adapters.memory import InMemoryEventRepository
from domain.entities import Measurement, StateChange
from usecases.record_event import RecordEvent

T = datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc)


def test_measurement_is_stored_as_measurement():
    repo = InMemoryEventRepository()
    record = RecordEvent(repo)
    assert record(Measurement("e1", "grelnik-1", "power", 1850, "W", T)) is True
    assert "e1" in repo.measurements
    assert not repo.state_changes


def test_state_change_is_stored_as_state_change():
    repo = InMemoryEventRepository()
    record = RecordEvent(repo)
    assert record(StateChange("e2", "grelnik-1", "on", True, None, "user", T)) is True
    assert "e2" in repo.state_changes
    assert not repo.measurements


def test_duplicate_returns_false():
    record = RecordEvent(InMemoryEventRepository())
    m = Measurement("e1", "grelnik-1", "power", 1850, "W", T)
    record(m)
    assert record(m) is False
