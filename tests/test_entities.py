from datetime import datetime, timezone

import pytest

from domain.entities import Measurement, StateChange
from domain.errors import InvalidEvent

T = datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc)


def measurement(**overrides):
    fields = dict(event_id="e1", device_id="grelnik-1", metric="power",
                  value=1850, unit="W", measured_at=T)
    fields.update(overrides)
    return Measurement(**fields)


def test_valid_measurement():
    m = measurement()
    assert m.value == 1850 and not m.is_boolean


def test_contact_is_boolean():
    assert measurement(metric="contact", value=True, unit=None).is_boolean


@pytest.mark.parametrize("field, value", [
    ("device_id", "grelnik.1"),
    ("device_id", "Grelnik"),
    ("metric", "Power"),
    ("value", float("nan")),
    ("value", "1850"),
    ("unit", None),
    ("measured_at", datetime(2026, 12, 1, 18, 0)),
])
def test_invalid_measurement(field, value):
    with pytest.raises(InvalidEvent):
        measurement(**{field: value})


def test_boolean_has_no_unit():
    with pytest.raises(InvalidEvent):
        measurement(metric="contact", value=True, unit="%")


def test_state_change_needs_known_trigger():
    StateChange("e2", "grelnik-1", "on", False, None, "automation", T)
    with pytest.raises(InvalidEvent):
        StateChange("e3", "grelnik-1", "on", False, None, "someone", T)


def test_measurement_is_immutable():
    with pytest.raises(AttributeError):
        measurement().value = 0
