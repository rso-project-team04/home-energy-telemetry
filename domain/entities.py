import math
import re
from dataclasses import dataclass
from datetime import datetime
from .errors import InvalidEvent


DEVICE_ID = re.compile(r"[a-z0-9_-]{1,64}") #without dots bc of NATS!
NAME = re.compile(r"[a-z][a-z0-9_]{0,63}")
TRIGGERS = {"user", "automation", "device"}

Value = float | bool


def _validate(event_id, device_id, name, value, unit, at) -> None:
    if not isinstance(event_id, str) or not event_id:
        raise InvalidEvent("missing event id")
    if not isinstance(device_id, str) or not DEVICE_ID.fullmatch(device_id):
        raise InvalidEvent(f"invalid deviceId: {device_id!r}")
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise InvalidEvent(f"invalid metric or attribute name: {name!r}")

    if isinstance(value, bool):
        if unit is not None:
            raise InvalidEvent("boolean value has no unit")
    elif isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise InvalidEvent("value must be a finite number")
        if not isinstance(unit, str) or not unit:
            raise InvalidEvent("numeric value needs a unit")
    else:
        raise InvalidEvent(f"value must be a number or boolean, got {type(value).__name__}")

    if not isinstance(at, datetime) or at.tzinfo is None:
        raise InvalidEvent("timestamp needs a timezone")


@dataclass(frozen=True)
class Measurement:
    event_id: str
    device_id: str
    metric: str
    value: Value
    unit: str | None
    measured_at: datetime

    def __post_init__(self): #auto validation
        _validate(self.event_id, self.device_id, self.metric,
                  self.value, self.unit, self.measured_at)

    @property
    def is_boolean(self) -> bool:
        return isinstance(self.value, bool)


@dataclass(frozen=True)
class StateChange:
    event_id: str
    device_id: str
    attribute: str
    value: Value
    unit: str | None
    trigger: str
    occurred_at: datetime

    def __post_init__(self):
        _validate(self.event_id, self.device_id, self.attribute,
                  self.value, self.unit, self.occurred_at)
        if self.trigger not in TRIGGERS:
            raise InvalidEvent(f"unknown trigger: {self.trigger!r}")
