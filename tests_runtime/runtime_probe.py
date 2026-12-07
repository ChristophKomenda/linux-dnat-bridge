import asyncio
import json
import ssl
import time
from pathlib import Path

import aiohttp

from snapshot import publish

BASE = "http://ha-test:8123"
CLIENT_ID = BASE + "/"
BRIDGE = "https://dnat-api:9110"

credentials = json.loads(
    Path("/fixture/credentials.json").read_text()
)

TOKEN = credentials["token"]
HOST = credentials["host_id"]
PASSWORD = credentials["password"]

RESULTS = []


def passed(name, **details):
    result = {
        "test": name,
        "status": "passed",
        **details,
    }

    RESULTS.append(result)
    print("PASS:", name, details, flush=True)


async def wait_for(check, description, timeout=180):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        result = await check()

        if result:
            return result

        await asyncio.sleep(2)

    raise AssertionError(
        f"Timeout: {description}"
    )


async def main():
    timeout = aiohttp.ClientTimeout(total=15)

    async with aiohttp.ClientSession(
        timeout=timeout
    ) as session:

        async def ready():
            try:
                async with session.get(
                    BASE + "/api/onboarding"
                ) as response:
                    return response.status == 200
            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
            ):
                return False

        await wait_for(
            ready, "Home Assistant startup", 300
        )

        passed("Home Assistant startup")

        async def request(
            method,
            path,
            expected=200,
            **kwargs,
        ):
            async with session.request(
                method,
                BASE + path,
                **kwargs,
            ) as response:

                assert response.status == expected, (
                    path,
                    response.status,
                )

                return await response.json()

        # Verify the actual bridge certificate and token.
        context = ssl.create_default_context(
            cafile="/fixture/cert.pem"
        )

        async with session.get(
            BRIDGE + "/api/v1/info",
            ssl=context,
            headers={
                "Authorization": "Bearer " + TOKEN
            },
        ) as response:
            assert response.status == 200
            info = await response.json()
            assert info["host_id"] == HOST
            assert info["data"]["read_only"] is True

        passed("Verified HTTPS API and host identity")

        # Create a disposable Home Assistant owner account.
        onboarding = await request(
            "POST",
            "/api/onboarding/users",
            json={
                "client_id": CLIENT_ID,
                "name": "DNAT Runtime Test",
                "username": "dnat-runtime",
                "password": PASSWORD,
                "language": "en",
            },
        )

        auth = await request(
            "POST",
            "/auth/token",
            data={
                "grant_type": "authorization_code",
                "code": onboarding["auth_code"],
                "client_id": CLIENT_ID,
            },
        )

        headers = {
            "Authorization": (
                "Bearer " + auth["access_token"]
            )
        }

        passed("Home Assistant onboarding and authentication")

        async def authenticated(
            method,
            path,
            **kwargs,
        ):
            return await request(
                method,
                path,
                headers=headers,
                **kwargs,
            )

        flow = await authenticated(
            "POST",
            "/api/config/config_entries/flow",
            json={
                "handler": "linux_dnat_bridge"
            },
        )

        assert flow["type"] == "form"

        path = (
            "/api/config/config_entries/flow/"
            + flow["flow_id"]
        )

        invalid = await authenticated(
            "POST",
            path,
            json={
                "url": BRIDGE,
                "token": "b" * 64,
            },
        )

        assert invalid["type"] == "form"
        assert (
            invalid.get("errors", {}).get("base")
            == "invalid_auth"
        )

        passed("Invalid API token rejected")

        valid = await authenticated(
            "POST",
            path,
            json={
                "url": BRIDGE,
                "token": TOKEN,
            },
        )

        assert valid["type"] == "create_entry", (
            valid.get("type"),
            valid.get("errors"),
            valid.get("reason"),
        )

        passed("Native configuration flow")

        async def registry():
            async with session.ws_connect(
                BASE + "/api/websocket"
            ) as ws:

                await ws.receive_json()

                await ws.send_json({
                    "type": "auth",
                    "access_token": auth[
                        "access_token"
                    ],
                })

                response = await ws.receive_json()
                assert response["type"] == "auth_ok"

                await ws.send_json({
                    "id": 1,
                    "type": "config/entity_registry/list",
                })

                response = await ws.receive_json()
                assert response["success"]

                return [
                    entity
                    for entity in response["result"]
                    if entity["platform"]
                    == "linux_dnat_bridge"
                ]

        async def entity_count(expected):
            entities = await registry()

            if len(entities) == expected:
                return entities

            return None

        entities = await wait_for(
            lambda: entity_count(23),
            "23 initial entities",
            120,
        )

        assert len({
            entity["unique_id"]
            for entity in entities
        }) == 23

        original_ids = {
            entity["unique_id"]: entity["entity_id"]
            for entity in entities
        }

        passed(
            "Initial device and entity discovery",
            entities=23,
        )

        async def state_by_key(key, redirect=None):
            entries = await registry()

            unique = (
                f"{HOST}:host:{key}"
                if redirect is None
                else (
                    f"{HOST}:redirect:{redirect}:{key}"
                )
            )

            entity = next(
                (
                    entry for entry in entries
                    if entry["unique_id"] == unique
                ),
                None,
            )

            if entity is None:
                return None

            return await authenticated(
                "GET",
                "/api/states/" + entity["entity_id"],
            )

        async def expected_state(
            key,
            value,
            redirect=None,
        ):
            data = await state_by_key(
                key, redirect
            )

            return bool(
                data and data["state"] == value
            )

        await wait_for(
            lambda: expected_state(
                "health", "healthy"
            ),
            "Healthy host state",
        )

        passed("Healthy host state")

        await wait_for(
            lambda: expected_state(
                "direct_reachable",
                "on",
                "fixture_1",
            ),
            "Direct endpoint reachable",
        )

        passed("Connectivity binary sensor")

        # Dynamic discovery.
        publish(count=3)

        entities = await wait_for(
            lambda: entity_count(47),
            "47 entities after redirect discovery",
            120,
        )

        current_ids = {
            entity["unique_id"]: entity["entity_id"]
            for entity in entities
        }

        assert all(
            current_ids.get(key) == value
            for key, value in original_ids.items()
        )

        passed(
            "Dynamic redirect discovery",
            entities=47,
        )

        passed("Existing entity identities preserved")

        # Stale snapshot must invalidate redirect sensors.
        publish(count=3, stale=True)

        await wait_for(
            lambda: expected_state(
                "snapshot_stale", "on"
            ),
            "Stale snapshot detection",
            120,
        )

        await wait_for(
            lambda: expected_state(
                "direct_reachable",
                "unavailable",
                "fixture_1",
            ),
            "Stale connectivity unavailable",
        )

        passed("Stale data protection")

        # Simulated connectivity failure.
        publish(count=3, failed=True)

        await wait_for(
            lambda: expected_state(
                "health", "degraded"
            ),
            "Degraded connectivity state",
            120,
        )

        await wait_for(
            lambda: expected_state(
                "alias_reachable",
                "off",
                "fixture_1",
            ),
            "Failed alias endpoint",
        )

        passed("Connectivity failure detection")

        # Recovery.
        publish(count=3)

        await wait_for(
            lambda: expected_state(
                "health", "healthy"
            ),
            "Connectivity recovery",
            120,
        )

        await wait_for(
            lambda: expected_state(
                "alias_reachable",
                "on",
                "fixture_1",
            ),
            "Recovered alias endpoint",
        )

        passed("Connectivity state recovery")

        final = await registry()

        assert len(final) == 47

        assert {
            entity["unique_id"]: entity["entity_id"]
            for entity in final
        } == current_ids

        passed("Final registry identity consistency")

        print(
            "RESULT_JSON=" + json.dumps(RESULTS),
            flush=True,
        )


if __name__ == "__main__":
    asyncio.run(main())
