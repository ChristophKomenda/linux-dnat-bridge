import asyncio
import json
import time
from pathlib import Path

import aiohttp

BASE = "http://ha-test:8123"
DOMAIN = "linux_dnat_bridge"
ROOT = Path("/lab-fixtures")
OUTPUT = Path("/lab-results")

TOKEN = json.loads(
    (OUTPUT / "session.json").read_text()
)["access_token"]

BASELINE = json.loads(
    (OUTPUT / "identities.json").read_text()
)

CREDS = {
    h: json.loads(
        (ROOT / h / "credentials.json").read_text()
    )
    for h in ("a", "b")
}

RESULTS = []

def passed(name, **details):
    RESULTS.append({
        "test": name,
        "status": "passed",
        **details,
    })
    print("PASS:", name, details, flush=True)

async def wait_for(check, description, timeout=180):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        if await check():
            return

        await asyncio.sleep(2)

    raise AssertionError("Timeout: " + description)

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

        async def entries():
            return await request(
                "GET",
                "/api/config/config_entries/entry"
                "?domain=" + DOMAIN,
            )

        async def registry():
            result = await ws_request(
                "config/entity_registry/list"
            )

            return [
                e for e in result
                if e["platform"] == DOMAIN
            ]

        async def identities():
            return {
                e["unique_id"]: e["entity_id"]
                for e in await registry()
            }

        async def start_flow(entry_id=None):

            data = {"handler": DOMAIN}

            if entry_id is not None:
                data["entry_id"] = entry_id

            flow = await request(
                "POST",
                "/api/config/config_entries/flow",
                json=data,
            )

            assert flow["type"] == "form"

            return (
                "/api/config/config_entries/flow/"
                + flow["flow_id"]
            )

        async def submit(path, host, token=None):

            return await request(
                "POST",
                path,
                json={
                    "url": f"https://dnat-{host}:9110",
                    "token": (
                        token if token is not None
                        else CREDS[host]["token"]
                    ),
                },
            )

        async def healthy(host):

            key = CREDS[host]["host_id"] + ":host:health"
            entity_id = BASELINE[key]

            async with session.get(
                BASE + "/api/states/" + entity_id,
                headers=headers,
            ) as response:

                if response.status != 200:
                    return False

                state = await response.json()

                return state["state"] == "healthy"

        initial = await entries()

        assert len(initial) == 2

        assert await identities() == BASELINE

        # Resolve the config entry from the actual
        # entity registry instead of guessing its ID.
        entry_ids = {}

        for host in ("a", "b"):

            prefix = CREDS[host]["host_id"] + ":"

            ids = {
                e["config_entry_id"]
                for e in await registry()
                if e["unique_id"].startswith(prefix)
            }

            assert len(ids) == 1
            entry_ids[host] = ids.pop()

        assert entry_ids["a"] != entry_ids["b"]

        passed("Two independent config entries")

        # Duplicate configuration.
        path = await start_flow()

        duplicate = await submit(path, "a")

        assert duplicate["type"] == "abort"
        assert duplicate["reason"] == "already_configured"

        assert len(await entries()) == 2

        passed("Duplicate host configuration rejected")

        # Reconfigure A with an invalid token.
        path = await start_flow(entry_ids["a"])

        invalid = await submit(
            path,
            "a",
            token="z" * 64,
        )

        assert invalid["type"] == "form"
        assert (
            invalid.get("errors", {}).get("base")
            == "invalid_auth"
        )

        passed("Invalid reconfiguration token rejected")

        # Attempt to replace A with B.
        wrong = await submit(path, "b")

        assert wrong["type"] == "abort"
        assert wrong["reason"] == "wrong_host"

        assert await identities() == BASELINE

        passed("Wrong host identity rejected")

        # Valid reconfiguration of A.
        path = await start_flow(entry_ids["a"])

        valid = await submit(path, "a")

        assert valid["type"] == "abort"
        assert valid["reason"] == "reconfigure_successful"

        async def both_healthy():
            return (
                await healthy("a")
                and await healthy("b")
                and await identities() == BASELINE
            )

        await wait_for(
            both_healthy,
            "Reconfiguration recovery",
        )

        passed(
            "Valid reconfiguration preserves identities",
            entities=70,
        )

        # Explicit reload.
        reload_result = await request(
            "POST",
            "/api/config/config_entries/entry/"
            + entry_ids["a"] + "/reload",
        )

        assert not reload_result.get("require_restart")

        await wait_for(
            both_healthy,
            "Config entry reload",
        )

        passed("Config entry reload preserves identities")

        # Verify device registry before removal.
        devices = await ws_request(
            "config/device_registry/list"
        )

        devices_a = [
            d for d in devices
            if entry_ids["a"] in d.get("config_entries", [])
        ]

        devices_b = [
            d for d in devices
            if entry_ids["b"] in d.get("config_entries", [])
        ]

        assert len(devices_a) == 4
        assert len(devices_b) == 2

        passed(
            "Independent device registry",
            host_a=4,
            host_b=2,
        )

        # Remove only disposable Host A.
        await request(
            "DELETE",
            "/api/config/config_entries/entry/"
            + entry_ids["a"],
        )

        baseline_b = {
            k: v
            for k, v in BASELINE.items()
            if k.startswith(
                CREDS["b"]["host_id"] + ":"
            )
        }

        async def cleanup_complete():
            current = await entries()

            return (
                len(current) == 1
                and current[0]["entry_id"] == entry_ids["b"]
                and await identities() == baseline_b
                and await healthy("b")
            )

        await wait_for(
            cleanup_complete,
            "Host A cleanup",
        )

        passed(
            "Host removal preserves Host B",
            remaining_entities=len(baseline_b),
        )

        devices = await ws_request(
            "config/device_registry/list"
        )

        assert not any(
            entry_ids["a"] in d.get("config_entries", [])
            for d in devices
        )

        assert not any(
            any(
                identifier[0] == DOMAIN
                and (
                    identifier[1] == CREDS["a"]["host_id"]
                    or identifier[1].startswith(
                        CREDS["a"]["host_id"] + ":"
                    )
                )
                for identifier in d.get("identifiers", [])
            )
            for d in devices
        )

        passed("Removed host devices cleaned up")

        (OUTPUT / "config-entry-lifecycle.json").write_text(
            json.dumps(RESULTS, indent=2)
        )

        print("RESULT_JSON=" + json.dumps(RESULTS))

asyncio.run(main())
