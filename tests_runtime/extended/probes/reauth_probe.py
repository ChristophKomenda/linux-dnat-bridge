import asyncio
import json
import sys
import time
from pathlib import Path

import aiohttp

MODE = sys.argv[1]
BASE = "http://ha-test:8123"
DOMAIN = "linux_dnat_bridge"

ROOT = Path("/lab-fixtures")
OUTPUT = Path("/lab-results")

credentials = json.loads(
    (ROOT / "credentials.json").read_text()
)

TOKEN = json.loads(
    (OUTPUT / "session.json").read_text()
)["access_token"]

HOST = credentials["host_id"]

BASELINE = {
    key: value
    for key, value in json.loads(
        (OUTPUT / "identities.json").read_text()
    ).items()
    if key.startswith(HOST + ":")
}

assert len(BASELINE) == 23

RESULTS = []

def passed(name, **details):
    RESULTS.append({
        "test": name,
        "status": "passed",
        **details,
    })
    print("PASS:", name, details, flush=True)

async def main():

    headers = {
        "Authorization": "Bearer " + TOKEN
    }

    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=30)
    ) as session:

        async def request(method, path, **kwargs):

            async with session.request(
                method,
                BASE + path,
                headers=headers,
                **kwargs
            ) as response:

                assert response.status == 200, (
                    path, response.status
                )

                return await response.json()

        async def ws_request(message_type, **kwargs):

            async with session.ws_connect(
                BASE + "/api/websocket"
            ) as ws:

                await ws.receive_json()

                await ws.send_json({
                    "type": "auth",
                    "access_token": TOKEN,
                })

                assert (
                    await ws.receive_json()
                )["type"] == "auth_ok"

                await ws.send_json({
                    "id": 1,
                    "type": message_type,
                    **kwargs,
                })

                while True:
                    result = await ws.receive_json()

                    if result.get("id") == 1:
                        assert result["success"]
                        return result["result"]

        async def registry():

            entries = await ws_request(
                "config/entity_registry/list"
            )

            return {
                e["unique_id"]: e["entity_id"]
                for e in entries
                if e["platform"] == DOMAIN
            }

        async def entries():

            return await request(
                "GET",
                "/api/config/config_entries/entry"
                "?domain=" + DOMAIN,
            )

        async def health():

            entity = BASELINE[
                HOST + ":host:health"
            ]

            result = await request(
                "GET",
                "/api/states/" + entity,
            )

            return result["state"]

        async def flows():

            result = await ws_request(
                "config_entries/flow/progress"
            )

            return [
                f for f in result
                if f.get("handler") == DOMAIN
                and f.get("step_id") == "reauth_confirm"
            ]

        current = await entries()

        assert len(current) == 1
        entry_id = current[0]["entry_id"]

        assert await registry() == BASELINE

        if MODE == "baseline":

            assert await health() == "healthy"
            assert not await flows()

            passed(
                "Healthy baseline before token rotation",
                entities=23,
            )

            (OUTPUT / "reauth-baseline.json").write_text(
                json.dumps({
                    "entry_id": entry_id,
                    "results": RESULTS,
                }, indent=2)
            )

            return

        previous = json.loads(
            (OUTPUT / "reauth-baseline.json").read_text()
        )

        assert entry_id == previous["entry_id"]

        RESULTS.extend(previous["results"])

        # Wait for the coordinator to discover
        # that the previously stored token is invalid.
        deadline = time.monotonic() + 240

        while time.monotonic() < deadline:

            active = await flows()

            if len(active) == 1:
                break

            await asyncio.sleep(3)

        else:
            raise AssertionError(
                "Automatic reauthentication not triggered"
            )

        passed("Automatic reauthentication triggered")

        path = (
            "/api/config/config_entries/flow/"
            + active[0]["flow_id"]
        )

        invalid = await request(
            "POST",
            path,
            json={
                "url": "https://dnat-b:9110",
                "token": "z" * 64,
            },
        )

        assert invalid["type"] == "form"

        assert (
            invalid.get("errors", {}).get("base")
            == "invalid_auth"
        )

        passed("Invalid replacement token rejected")

        valid = await request(
            "POST",
            path,
            json={
                "url": "https://dnat-b:9110",
                "token": credentials["token"],
            },
        )

        assert valid["type"] == "abort"
        assert valid["reason"] == "reauth_successful"

        passed("Valid replacement token accepted")

        deadline = time.monotonic() + 240

        while time.monotonic() < deadline:

            current = await entries()

            if (
                len(current) == 1
                and current[0]["entry_id"] == entry_id
                and current[0]["state"] == "loaded"
                and await health() == "healthy"
                and await registry() == BASELINE
            ):
                break

            await asyncio.sleep(3)

        else:
            raise AssertionError(
                "Recovery after reauthentication failed"
            )

        passed("Automatic recovery after reauthentication")

        assert not await flows()

        passed(
            "Config entry and entity identities preserved",
            entities=23,
        )

        (OUTPUT / "reauthentication.json").write_text(
            json.dumps(RESULTS, indent=2)
        )

        print(
            "RESULT_JSON=" + json.dumps(RESULTS),
            flush=True,
        )

asyncio.run(main())
