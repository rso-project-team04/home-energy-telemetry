import json

import pytest

from adapters.cloudevents import MEASUREMENT, STATE_CHANGE, parse
from domain.entities import Measurement, StateChange
from domain.errors import InvalidEvent


def measurement_event(**data):
    payload = {"metric": "power", "value": 1850, "unit": "W"}
    payload.update(data)
    return {
        "specversion": "1.0",
        "type": MEASUREMENT,
        "source": "/device-service",
        "id": "6f1c2a9e-3b7d-4c51-9a0e-2d8f4b7c1e05",
        "time": "2026-12-01T18:00:00Z",
        "subject": "grelnik-1",
        "datacontenttype": "application/json",
        "data": payload,
    }


def encode(event) -> bytes:
    return json.dumps(event).encode()


def test_parses_measurement():
    m = parse("telemetry.grelnik-1.power", encode(measurement_event()))
    assert isinstance(m, Measurement)
    assert m.value == 1850
    assert m.measured_at.tzinfo is not None


def test_parses_state_change():
    event = measurement_event()
    event["type"] = STATE_CHANGE
    event["data"] = {"attribute": "on", "value": False, "unit": None, "trigger": "automation"}
    s = parse("device.grelnik-1.state.on", encode(event))
    assert isinstance(s, StateChange)
    assert s.trigger == "automation"


@pytest.mark.parametrize("subject, body", [
    ("telemetry.grelnik-1.power", b"not json"),
    ("telemetry.grelnik-1.power", b"\xff"),
    ("telemetry.grelnik-1.power", b'{"specversion": "1.0", "value": NaN}'),
    ("telemetry.grelnik-1.power", b"[1, 2]"),
    ("telemetry.grelnik-1.power", encode({**measurement_event(), "specversion": "0.3"})),
    ("telemetry.grelnik-1.power", encode({**measurement_event(), "type": "something.else.v1"})),
    ("telemetry.grelnik-1.power", encode({**measurement_event(), "time": "yesterday"})),
    ("telemetry.grelnik-1.temperature", encode(measurement_event())),
    ("telemetry.grelnik-1.power", encode(measurement_event(unit=None))),
])
def test_invalid_event(subject, body):
    with pytest.raises(InvalidEvent):
        parse(subject, body)
