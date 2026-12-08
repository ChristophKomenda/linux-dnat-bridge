import asyncio
import hashlib
import json
import secrets
import time
from pathlib import Path

import aiohttp

BASE = "http://ha-test:8123"
CLIENT_ID = BASE + "/"
DOMAIN = "linux_dnat_bridge"

FIXTURES = Path("/lab-fixtures")

CREDS = {
    host: json.loads(
        (FIXTURES / host / "credentials.json").read_text()
    )
    for host in ("a", "b")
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
        result = await check()

        if result:
            return result

        await asyncio.sleep(2)

    raise AssertionError("Timeout: " + description)

def publish(host, count=1, failed=False):
    redirects = []

    for index in range(count):
        redirects.append({
            "name": f"fixture_{index + 1}",
            "status": (
                "alias_unreachable"
                if failed else "both_reachable"
            ),
            "direct": {
                "status": "reachable",
                "latency_ms": 1.5,
            },
            "alias": {
                "status": (
                    "timeout" if failed else "reachable"
                ),
                "latency_ms": (
                    None if failed else 2.5
                ),
            },
        })

    target = FIXTURES / host / "snapshot.json"
    temporary = target.with_suffix(".probe.tmp")

    temporary.write_text(json.dumps({
        "schema_version": 1,
        "observed_at": time.time(),
        "redirects": redirects,
    }))

    temporary.replace(target)

async def main():
    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=20)
    ) as session:

        async def request(method, path, **kwargs):
            async with session.request(
                method,
                BASE + path,
                **kwargs
            ) as response:
                assert response.status == 200, (
                    path, response.status
                )
                return await response.json()

        # Disposable owner account, isolated HA only.
        onboarding = await request(
            "POST",
            "/api/onboarding/users",
            json={
                "client_id": CLIENT_ID,
                "name": "DNAT Multi-Host Test",
                "username": "dnat-test",
                "password": secrets.token_urlsafe(32),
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

        access_token = auth["access_token"]

        headers = {
            "Authorization": "Bearer " + access_token
        }

        passed("Isolated Home Assistant authentication")

        async def authenticated(method, path, **kwargs):
            return await request(
                method, path,
                headers=headers,
                **kwargs
            )

        async def ws_request(message_type, **kwargs):
            async with session.ws_connect(
                BASE + "/api/websocket"
            ) as ws:

                await ws.receive_json()

                await ws.send_json({
                    "type": "auth",
                    "access_token": access_token,
                })

                response = await ws.receive_json()
                assert response["type"] == "auth_ok"

                await ws.send_json({
                    "id": 1,
                    "type": message_type,
                    **kwargs,
                })

                while True:
                    response = await ws.receive_json()

                    if response.get("id") == 1:
                        assert response["success"]
                        return response["result"]

        async def registry(host=None):
            entries = await ws_request(
                "config/entity_registry/list"
            )

            entries = [
                e for e in entries
                if e["platform"] == DOMAIN
            ]

            if host is not None:
                prefix = CREDS[host]["host_id"] + ":"

                entries = [
                    e for e in entries
                    if e["unique_id"].startswith(prefix)
                ]

            return entries

        async def expected_count(host, count):
            entries = await registry(host)

            return entries if len(entries) == count else None

        async def add_host(host):
            flow = await authenticated(
                "POST",
                "/api/config/config_entries/flow",
                json={"handler": DOMAIN},
            )

            assert flow["type"] == "form"

            result = await authenticated(
                "POST",
                "/api/config/config_entries/flow/"
                + flow["flow_id"],
                json={
                    "url": f"https://dnat-{host}:9110",
                    "token": CREDS[host]["token"],
                },
            )

            assert result["type"] == "create_entry", (
                result.get("type"),
                result.get("errors"),
                result.get("reason"),
            )

        async def get_state(host, metric, redirect=None):
            host_id = CREDS[host]["host_id"]

            unique_id = (
                f"{host_id}:host:{metric}"
                if redirect is None
                else f"{host_id}:redirect:{redirect}:{metric}"
            )

            entries = await registry(host)

            entity = next(
                (
                    e for e in entries
                    if e["unique_id"] == unique_id
                ),
                None
            )

            if entity is None:
                return None

            result = await authenticated(
                "GET",
                "/api/states/" + entity["entity_id"],
            )

            return result["state"]

        async def state_is(host, metric, expected,
                           redirect=None):
            return (
                await get_state(host, metric, redirect)
                == expected
            )

        publish("a")
        publish("b")

        await add_host("a")

        entries_a = await wait_for(
            lambda: expected_count("a", 23),
            "23 Host A entities",
        )

        passed("Host A configuration", entities=23)

        await add_host("b")

        entries_b = await wait_for(
            lambda: expected_count("b", 23),
            "23 Host B entities",
        )

        passed("Host B configuration", entities=23)

        all_entries = await registry()

        assert len(all_entries) == 46

        assert len({
            e["unique_id"] for e in all_entries
        }) == 46

        assert len({
            e["entity_id"] for e in all_entries
        }) == 46

        passed(
            "Multi-host entity identity isolation",
            entities=46,
        )

        baseline = {
            e["unique_id"]: e["entity_id"]
            for e in all_entries
        }

        for host in ("a", "b"):
            await wait_for(
                lambda: state_is(
                    host, "health", "healthy"
                ),
                f"Host {host} healthy",
            )

        passed("Both hosts healthy")

        # Fail only Host A's synthetic alias observation.
        publish("a", failed=True)

        await wait_for(
            lambda: state_is(
                "a", "health", "degraded"
            ),
            "Host A degraded",
        )

        await wait_for(
            lambda: state_is(
                "a", "alias_reachable", "off",
                "fixture_1"
            ),
            "Host A alias failure",
        )

        assert await state_is(
            "b", "health", "healthy"
        )

        assert await state_is(
            "b", "alias_reachable", "on",
            "fixture_1"
        )

        passed("Host A failure isolated from Host B")

        publish("a")

        await wait_for(
            lambda: state_is(
                "a", "health", "healthy"
            ),
            "Host A recovered",
        )

        passed("Host A automatic recovery")

        # Increase Host A redirect count only.
        publish("a", count=3)

        await wait_for(
            lambda: expected_count("a", 47),
            "47 Host A entities",
        )

        final_a = await registry("a")
        final_b = await registry("b")

        assert len(final_a) == 47
        assert len(final_b) == 23

        passed(
            "Independent dynamic discovery",
            host_a=47,
            host_b=23,
            total=70,
        )

        final = await registry()

        current = {
            e["unique_id"]: e["entity_id"]
            for e in final
        }

        assert len(current) == 70

        assert all(
            current.get(key) == value
            for key, value in baseline.items()
        )

        passed(
            "Existing entity identities preserved",
            original_entities=46,
        )

        async with session.get(
            BASE
            + "/linux_dnat_bridge/frontend/"
            + "linux-dnat-bridge-card.js",
            headers=headers,
        ) as response:

            assert response.status == 200

            content = await response.read()
            assert len(content) > 100

        source = Path(
            "/config/custom_components/"
            "linux_dnat_bridge/frontend/"
            "linux-dnat-bridge-card.js"
        ).read_bytes()

        assert hashlib.sha256(content).digest() == (
            hashlib.sha256(source).digest()
        )

        passed("Native dashboard resource integrity")

        Path("/lab-results/identities.json").write_text(
            json.dumps(current, indent=2)
        )

        Path("/lab-results/session.json").write_text(
            json.dumps({"access_token": access_token})
        )

        Path("/lab-results/multihost.json").write_text(
            json.dumps(RESULTS, indent=2)
        )

        print(
            "RESULT_JSON=" + json.dumps(RESULTS),
            flush=True,
        )

asyncio.run(main())
