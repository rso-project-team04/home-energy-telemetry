"""Sends the power of every device in device-service to NATS every 5 s, like smart plugs would.

    python -m scripts.power_simulator
    python -m scripts.power_simulator --devices-url http://localhost:8000
"""
import argparse
import asyncio
import json
import os
import urllib.request
from datetime import datetime, timezone

import nats

from scripts.publish_test_events import SAMPLE_EVERY, power


def fetch_devices(devices_url: str) -> list[dict]:
    with urllib.request.urlopen(f"{devices_url}/devices", timeout=3) as response:
        return json.load(response)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default=os.getenv("NATS_URL", "nats://localhost:4222"))
    parser.add_argument("--devices-url", default=os.getenv("DEVICES_URL", "http://localhost:8000"))
    args = parser.parse_args()

    nc = await nats.connect(args.url)
    js = nc.jetstream()
    print(f"sending power from {args.devices_url} every {SAMPLE_EVERY.seconds} s, Ctrl+C to stop")
    last: dict[str, float] = {}
    try:
        while True:
            now = datetime.now(timezone.utc)
            try:
                # urllib blocks, keep it off the event loop
                devices = await asyncio.to_thread(fetch_devices, args.devices_url)
            except (OSError, ValueError) as error:
                # send nothing; telemetry stops counting a device after 2 minutes without power
                print(f"{now:%H:%M:%S} device-service not reachable: {error}")
                devices = []
            for d in devices:
                if not d["online"]:
                    continue  # an offline plug sends nothing
                device_id, watts = str(d["id"]), float(d["power_draw"])
                await power(js, device_id, now, watts)
                if last.get(device_id) != watts:
                    print(f"{now:%H:%M:%S} device {device_id} ({d['name']}): {watts:g} W")
                    last[device_id] = watts
            await asyncio.sleep(SAMPLE_EVERY.total_seconds())
    finally:
        await nc.drain()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
