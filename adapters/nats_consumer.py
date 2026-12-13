import asyncio
import logging

import nats
from nats.errors import TimeoutError as FetchTimeout
from nats.js.api import AckPolicy, ConsumerConfig, DeliverPolicy

from adapters.cloudevents import parse
from domain.errors import InvalidEvent
from usecases.record_event import RecordEvent

log = logging.getLogger(__name__)

#two consumers - one for each stream
SUBSCRIPTIONS = [
    ("TELEMETRY", "telemetry-measurements", "telemetry.>"),
    ("DEVICE_EVENTS", "telemetry-state", "device.*.state.>"),
] # (stream, durable consumer, subject filter)
DLQ_SUBJECT = "dlq.telemetry"
RETRY_DELAY = 5
MAX_RETRY_DELAY = 60


class NatsConsumer:
    def __init__(self, url: str, record: RecordEvent):
        self._url = url
        self._record = record
        self._nc = None
        self._tasks: list[asyncio.Task] = []

    async def start(self) -> None:
        """connects to NATS, creates consumer for each stream, creates loop that reads from stream"""
        self._nc = await nats.connect(self._url, max_reconnect_attempts=-1) #infinite reconnection attempts
        js = self._nc.jetstream()
        for stream, durable, subject in SUBSCRIPTIONS:
            sub = await js.pull_subscribe(
                subject,
                durable=durable,
                stream=stream,
                config=ConsumerConfig(
                    ack_policy=AckPolicy.EXPLICIT,
                    deliver_policy=DeliverPolicy.ALL,
                    ack_wait=30,
                    max_deliver=-1,
                ),
            )
            self._tasks.append(asyncio.create_task(self._run(sub, js.publish)))

    async def _run(self, sub, publish) -> None:
        """fetches messages in batches of max 50 and handle them"""
        while True:
            try:
                messages = await sub.fetch(batch=50, timeout=5)
            except FetchTimeout:
                continue
            except Exception:
                log.exception("fetch failed, retrying")
                await asyncio.sleep(1)
                continue
            for msg in messages:
                await self.handle(msg, publish)

    async def handle(self, msg, publish) -> None:
        """converts message into even, saves it in NATS and answers"""
        try:
            event = parse(msg.subject, msg.data)
        except InvalidEvent as e:
            log.warning("invalid event on %s: %s", msg.subject, e)
            try:
                await publish(DLQ_SUBJECT, msg.data,
                              headers={"Error": str(e), "Original-Subject": msg.subject}) #if broken message -> send to DLQ
            except Exception:
                log.exception("could not publish to DLQ")
                await msg.nak(delay=RETRY_DELAY)
                return
            await msg.term() #tells NATS to stop sending this message
            return

        try:
            # psycopg is blocking, keep it off the event loop
            is_new = await asyncio.to_thread(self._record, event)
        except Exception:
            log.exception("could not store event %s", event.event_id)
            attempt = msg.metadata.num_delivered
            await msg.nak(delay=min(RETRY_DELAY * attempt, MAX_RETRY_DELAY)) #if base doesnt work, tell NATS to send message again later(with increasing delays)
            return

        if not is_new:
            log.info("duplicate event %s ignored", event.event_id)
        await msg.ack() #confirms its done

    def is_connected(self) -> bool:
        return self._nc is not None and self._nc.is_connected

    async def stop(self) -> None:
        """at shutdown it cleanly stops, so last confirms dont get lost"""
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        if self._nc is not None:
            await self._nc.drain()
