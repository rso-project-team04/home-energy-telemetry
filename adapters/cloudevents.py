import json
from datetime import datetime

from domain.entities import Measurement, StateChange
from domain.errors import InvalidEvent

MEASUREMENT = "si.rso.homeenergy.MeritevIzmerjena.v1"
STATE_CHANGE = "si.rso.homeenergy.StanjeNapraveSpremenjeno.v1"


def _reject_constant(name: str):
    raise InvalidEvent(f"invalid JSON value: {name}")


def _parse_time(value) -> datetime:
    if not isinstance(value, str):
        raise InvalidEvent("missing time")
    try:
        return datetime.fromisoformat(value)
    except ValueError as e:
        raise InvalidEvent(f"invalid time: {value!r}") from e


def parse(subject: str, data: bytes) -> Measurement | StateChange:
    """creates domain object from NATS message"""
    try:
        envelope = json.loads(data, parse_constant=_reject_constant)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise InvalidEvent(f"not valid JSON: {e}") from e

    if not isinstance(envelope, dict):
        raise InvalidEvent("event must be a JSON object")
    if envelope.get("specversion") != "1.0":
        raise InvalidEvent("specversion must be 1.0")

    payload = envelope.get("data")
    if not isinstance(payload, dict):
        raise InvalidEvent("data must be a JSON object")

    kind = envelope.get("type")
    event_id = envelope.get("id")
    device_id = envelope.get("subject")
    at = _parse_time(envelope.get("time"))

    if kind == MEASUREMENT:
        event = Measurement(event_id, device_id, payload.get("metric"),
                            payload.get("value"), payload.get("unit"), at)
        expected = f"telemetry.{event.device_id}.{event.metric}"
    elif kind == STATE_CHANGE:
        event = StateChange(event_id, device_id, payload.get("attribute"),
                            payload.get("value"), payload.get("unit"),
                            payload.get("trigger"), at)
        expected = f"device.{event.device_id}.state.{event.attribute}"
    else:
        raise InvalidEvent(f"unknown event type: {kind!r}")

    if subject != expected:
        raise InvalidEvent(f"NATS subject {subject!r} does not match the event")
    return event
