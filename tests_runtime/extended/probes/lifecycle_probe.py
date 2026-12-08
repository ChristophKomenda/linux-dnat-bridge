import asyncio
import json
import sys
import time
from pathlib import Path

import aiohttp

MODE = sys.argv[1]
BASE = "http://ha-test:8123"

ROOT = Path("/lab-fixtures")
RESULTS = Path("/lab-results")

TOKEN = json.loads(
    (RESULTS / "session.json").read_text()
)["access_token"]

BASELINE = json.loads(
    (RESULTS / "identities.json").read_text()
)

CREDS = {
    host: json.loads(
        (ROOT / host / "credentials.json").read_text()
    )
    for host in ("a", "b")
}

async def main():
    headers = {
        "Authorization": "Bearer " + TOKEN
    }

    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=15)
    ) as session:

        async def registry():
            async with session.ws_connect(
                BASE + "/api/websocket"
            ) as ws:

                await ws.receive_json()

                await ws.send_json({
                    "type": "auth",
                    "access_token": TOKEN,
                })

                response = await ws.receive_json()

                assert response["type"] == "auth_ok"

                await ws.send_json({
                    "id": 1,
                    "type": "config/entity_registry/list",
                })

                response = await ws.receive_json()

                assert response["success"]

                return {
                    entry["unique_id"]: entry["entity_id"]
                    for entry in response["result"]
                    if entry["platform"]
                    == "linux_dnat_bridge"
                }

        async def state(host):
            key = (
                CREDS[host]["host_id"]
                + ":host:health"
            )

            entity = BASELINE[key]

            async with session.get(
                BASE + "/api/states/" + entity,
                headers=headers,
            ) as response:

                if response.status != 200:
                    return None

                return (await response.json())["state"]

        expected = {
            "baseline": ("healthy", "healthy"),
            "outage": ("unavailable", "healthy"),
            "recovery": ("healthy", "healthy"),
            "restart": ("healthy", "healthy"),
        }[MODE]

        deadline = time.monotonic() + 240

        while time.monotonic() < deadline:

            try:
                current = await registry()

                states = (
                    await state("a"),
                    await state("b"),
                )

                if (
                    current == BASELINE
                    and states == expected
                ):
                    break

            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
            ):
                pass

            await asyncio.sleep(3)

        else:
            raise AssertionError(
                f"Lifecycle timeout: {MODE}"
            )

        result = {
            "test": MODE,
            "status": "passed",
            "host_a": states[0],
            "host_b": states[1],
            "entities": len(current),
            "identities_preserved": True,
        }

        (RESULTS / f"lifecycle-{MODE}.json").write_text(
            json.dumps(result, indent=2)
        )

        print("PASS:", result, flush=True)

asyncio.run(main())
