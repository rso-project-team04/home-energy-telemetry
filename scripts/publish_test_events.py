"""Publishes test events to NATS, so graphs and energy can be tried without device-service.

    python -m scripts.publish_test_events --device 2 --hours 2
    python -m scripts.publish_test_events --device 2 --hours 0 --live
    python -m scripts.publish_test_events --broken
"""
import argparse
import asyncio
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import nats

from adapters.cloudevents import MEASUREMENT, STATE_CHANGE

SAMPLE_EVERY = timedelta(seconds=5)


def envelope(kind: str, device: str, at: datetime, data: dict) -> dict:
    return {
        "specversion": "1.0",
        "type": kind,
        "source": "/test-script",
        "id": str(uuid.uuid4()),
        "time": at.isoformat().replace("+00:00", "Z"),
        "subject": device,
        "datacontenttype": "application/json",
        "data": data,
    }


async def publish(js, subject: str, event: dict) -> None:
    # same id in the header, so JetStream drops a resent copy, like with the outbox
    await js.publish(subject, json.dumps(event).encode(), headers={"Nats-Msg-Id": event["id"]})


async def power(js, device: str, at: datetime, watts: float) -> None:
    data = {"metric": "power", "value": watts, "unit": "W"}
    await publish(js, f"telemetry.{device}.power", envelope(MEASUREMENT, device, at, data))


async def switch(js, device: str, at: datetime, on: bool) -> None:
    data = {"attribute": "on", "value": on, "unit": None, "trigger": "user"}
    await publish(js, f"device.{device}.state.on", envelope(STATE_CHANGE, device, at, data))


def is_on(at: datetime, start: datetime, toggle: timedelta) -> bool:
    # on for one toggle period, off for the next one, and so on
    return (at - start) // toggle % 2 == 0


async def history(js, device: str, watts: float, start: datetime, toggle: timedelta) -> bool | None:
    """Past events from start until now, with the time they would have had."""
    now = datetime.now(timezone.utc)
    at, previous, count = start, None, 0
    while at < now:
        on = is_on(at, start, toggle)
        if on != previous:
            await switch(js, device, at, on)
            previous = on
        await power(js, device, at, watts if on else 0)
        at += SAMPLE_EVERY
        count += 1
    print(f"history: {count} power measurements for device {device}")
    return previous


async def live(js, device: str, watts: float, start: datetime, toggle: timedelta,
               previous: bool | None) -> None:
    """Keeps sending like a real heater: power every 5 s, switching every toggle period."""
    print("live: sending every 5 s, Ctrl+C to stop")
    while True:
        now = datetime.now(timezone.utc)
        on = is_on(now, start, toggle)
        if on != previous:
            await switch(js, device, now, on)
            print(f"{now:%H:%M:%S} device {device} {'on' if on else 'off'}")
            previous = on
        await power(js, device, now, watts if on else 0)
        await asyncio.sleep(SAMPLE_EVERY.total_seconds())


async def broken(js, device: str) -> None:
    # telemetry should move this to dlq.telemetry and keep processing the rest
    await js.publish(f"telemetry.{device}.power", b"not json")
    print("broken: sent one invalid message, look for it with: nats stream view DLQ")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default=os.getenv("NATS_URL", "nats://localhost:4222"))
    parser.add_argument("--device", default="2", help="device id as in device-service (heater is 2)")
    parser.add_argument("--watts", type=float, default=2000)
    parser.add_argument("--hours", type=float, default=2, help="how much history to send, 0 for none")
    parser.add_argument("--toggle-minutes", type=float, default=15)
    parser.add_argument("--live", action="store_true", help="keep sending after the history")
    parser.add_argument("--broken", action="store_true", help="send one invalid message")
    args = parser.parse_args()

    toggle = timedelta(minutes=args.toggle_minutes)
    start = datetime.now(timezone.utc) - timedelta(hours=args.hours)

    nc = await nats.connect(args.url)
    js = nc.jetstream()
    try:
        if args.broken:
            await broken(js, args.device)
            return
        previous = await history(js, args.device, args.watts, start, toggle)
        if args.live:
            await live(js, args.device, args.watts, start, toggle, previous)
    finally:
        await nc.drain()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
