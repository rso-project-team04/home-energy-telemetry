import asyncio
import json
from types import SimpleNamespace

from adapters.memory import InMemoryEventRepository
from adapters.nats_consumer import DLQ_SUBJECT, MAX_RETRY_DELAY, RETRY_DELAY, NatsConsumer
from usecases.record_event import RecordEvent

SUBJECT = "telemetry.grelnik-1.power"
VALID = json.dumps({
    "specversion": "1.0",
    "type": "si.rso.homeenergy.MeritevIzmerjena.v1",
    "source": "/device-service",
    "id": "6f1c2a9e-3b7d-4c51-9a0e-2d8f4b7c1e05",
    "time": "2026-12-01T18:00:00Z",
    "subject": "grelnik-1",
    "datacontenttype": "application/json",
    "data": {"metric": "power", "value": 1850, "unit": "W"},
}).encode()


class FakeMsg:
    def __init__(self, data, subject=SUBJECT, delivered=1):
        self.subject = subject
        self.data = data
        self.metadata = SimpleNamespace(num_delivered=delivered)
        self.result = None

    async def ack(self):
        self.result = "ack"

    async def term(self):
        self.result = "term"

    async def nak(self, delay=None):
        self.result = ("nak", delay)


class FakePublish:
    def __init__(self, fail=False):
        self.fail = fail
        self.sent = []

    async def __call__(self, subject, data, headers=None):
        if self.fail:
            raise ConnectionError("nats is down")
        self.sent.append((subject, data, headers))


class BrokenRepository(InMemoryEventRepository):
    def add_measurement(self, measurement):
        raise ConnectionError("db is down")


def handle(msg, repo=None, publish=None):
    consumer = NatsConsumer("nats://unused:4222", RecordEvent(repo or InMemoryEventRepository()))
    asyncio.run(consumer.handle(msg, publish or FakePublish()))
    return msg


def test_valid_event_is_stored_and_acked():
    repo = InMemoryEventRepository()
    assert handle(FakeMsg(VALID), repo).result == "ack"
    assert len(repo.measurements) == 1


def test_duplicate_is_acked():
    repo = InMemoryEventRepository()
    handle(FakeMsg(VALID), repo)
    assert handle(FakeMsg(VALID), repo).result == "ack"
    assert len(repo.measurements) == 1


def test_invalid_event_goes_to_dlq_and_is_terminated():
    publish = FakePublish()
    msg = handle(FakeMsg(b"not json"), publish=publish)
    assert msg.result == "term"
    subject, data, headers = publish.sent[0]
    assert subject == DLQ_SUBJECT
    assert data == b"not json"
    assert headers["Original-Subject"] == SUBJECT


def test_invalid_event_is_retried_when_dlq_is_down():
    msg = handle(FakeMsg(b"not json"), publish=FakePublish(fail=True))
    assert msg.result == ("nak", RETRY_DELAY)


def test_storage_error_is_retried_with_growing_delay():
    assert handle(FakeMsg(VALID, delivered=1), BrokenRepository()).result == ("nak", RETRY_DELAY)
    assert handle(FakeMsg(VALID, delivered=2), BrokenRepository()).result == ("nak", 2 * RETRY_DELAY)
    assert handle(FakeMsg(VALID, delivered=50), BrokenRepository()).result == ("nak", MAX_RETRY_DELAY)
