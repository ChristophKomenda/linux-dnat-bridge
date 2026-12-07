"""Read-only asynchronous Linux DNAT Bridge API client."""

import asyncio
import json
import math
import re
import uuid

from urllib.parse import urlsplit, urlunsplit

import aiohttp

from .const import MAX_RESPONSE_BYTES, REQUEST_TIMEOUT


class BridgeError(Exception):
    """Base API error."""


class AuthenticationError(BridgeError):
    """Authentication failed."""


class ConnectionError(BridgeError):
    """Connection or server failure."""


class ProtocolError(BridgeError):
    """Invalid or incompatible API response."""


STATUSES = {
    "both_reachable",
    "alias_unreachable",
    "direct_unreachable",
    "both_unreachable",
    "unsupported_udp",
}

HEALTH_STATES = {
    "healthy",
    "degraded",
    "unknown",
    "stale",
}


def normalize_url(value):
    """Require HTTPS and reject credentials and arbitrary paths."""

    try:
        parts = urlsplit(value.strip())

        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
            or parts.query
            or parts.fragment
            or parts.path not in ("", "/")
        ):
            raise ValueError

        port = parts.port

        if port is not None and not 1 <= port <= 65535:
            raise ValueError

        return urlunsplit((
            "https",
            parts.netloc,
            "",
            "",
            "",
        ))

    except (ValueError, AttributeError):
        raise ProtocolError(
            "A valid HTTPS server URL is required"
        ) from None


def validate_token(token):
    if not isinstance(token, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{32,256}", token
    ):
        raise ProtocolError("Invalid token format")

    return token


def validate_envelope(payload, expected_host_id=None):
    if not isinstance(payload, dict):
        raise ProtocolError("Invalid response")

    if (
        type(payload.get("api_version")) is not int
        or payload["api_version"] != 1
    ):
        raise ProtocolError("Unsupported API version")

    try:
        host_id = str(uuid.UUID(payload["host_id"]))
    except (KeyError, ValueError, TypeError, AttributeError):
        raise ProtocolError("Invalid host identity") from None

    if expected_host_id is not None and host_id != expected_host_id:
        raise ProtocolError("Host identity changed")

    data = payload.get("data")

    if not isinstance(data, dict):
        raise ProtocolError("Invalid response data")

    return host_id, data


def is_number(value):
    try:
        return (
            type(value) in (int, float)
            and math.isfinite(value)
        )
    except OverflowError:
        return False


def validate_diagnostics(data):
    health = data.get("health")
    redirects = data.get("redirects")

    if not isinstance(health, dict):
        raise ProtocolError("Missing health data")

    if health.get("status") not in HEALTH_STATES:
        raise ProtocolError("Invalid health status")

    if not isinstance(redirects, list) or len(redirects) > 256:
        raise ProtocolError("Invalid redirect list")

    for key in (
        "redirect_count",
        "monitored_count",
        "healthy_count",
        "failed_count",
        "unsupported_count",
    ):
        value = health.get(key)

        if type(value) is not int or not 0 <= value <= 256:
            raise ProtocolError("Invalid health counter")

    age = health.get("snapshot_age_seconds")

    if not is_number(age) or age < 0:
        raise ProtocolError("Invalid snapshot age")

    observed_at = health.get("observed_at")

    if not is_number(observed_at) or observed_at <= 0:
        raise ProtocolError("Invalid observation timestamp")

    names = set()

    for redirect in redirects:
        if not isinstance(redirect, dict):
            raise ProtocolError("Invalid redirect")

        name = redirect.get("name")

        if not isinstance(name, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name
        ):
            raise ProtocolError("Invalid redirect identity")

        if name in names:
            raise ProtocolError("Duplicate redirect identity")

        names.add(name)

        if redirect.get("status") not in STATUSES:
            raise ProtocolError("Invalid redirect status")

        if redirect["status"] == "unsupported_udp":
            continue

        for side in ("direct", "alias"):
            endpoint = redirect.get(side)

            if not isinstance(endpoint, dict):
                raise ProtocolError("Missing endpoint")

            if endpoint.get("status") not in (
                "reachable",
                "timeout",
                "refused",
                "network_error",
            ):
                raise ProtocolError("Invalid endpoint status")

            latency = endpoint.get("latency_ms")

            if endpoint["status"] == "reachable":
                if not is_number(latency) or latency < 0:
                    raise ProtocolError("Invalid latency")
            elif latency is not None:
                raise ProtocolError("Unexpected latency")

    if health["redirect_count"] != len(redirects):
        raise ProtocolError("Inconsistent redirect count")

    return data


class BridgeClient:
    """API client using Home Assistant's shared HTTP session."""

    def __init__(
        self,
        session,
        url,
        token,
        host_id=None,
    ):
        self.session = session
        self.url = normalize_url(url)
        self.token = validate_token(token)
        self.host_id = host_id

    async def get(self, endpoint):
        if endpoint not in (
            "info",
            "diagnostics",
            "intelligence",
        ):
            raise ProtocolError("Unsupported endpoint")

        try:
            async with self.session.get(
                f"{self.url}/api/v1/{endpoint}",
                headers={
                    "Authorization": "Bearer " + self.token,
                    "Accept": "application/json",
                },
                timeout=aiohttp.ClientTimeout(
                    total=REQUEST_TIMEOUT
                ),
                allow_redirects=False,
                ssl=True,
            ) as response:

                if response.status in (401, 403):
                    raise AuthenticationError(
                        "Authentication failed"
                    )

                if response.status != 200:
                    raise ConnectionError(
                        f"Unexpected HTTP status {response.status}"
                    )

                body = bytearray()

                async for chunk in response.content.iter_chunked(8192):
                    body.extend(chunk)

                    if len(body) > MAX_RESPONSE_BYTES:
                        raise ProtocolError(
                            "Response exceeds size limit"
                        )

                try:
                    payload = json.loads(body)
                except (ValueError, UnicodeError):
                    raise ProtocolError(
                        "Invalid JSON response"
                    ) from None

        except (aiohttp.ClientError, asyncio.TimeoutError):
            raise ConnectionError(
                "Unable to connect securely"
            ) from None

        host_id, data = validate_envelope(
            payload,
            self.host_id,
        )

        return host_id, data

    async def info(self):
        host_id, data = await self.get("info")

        if (
            data.get("product") != "linux-dnat-bridge"
            or data.get("read_only") is not True
        ):
            raise ProtocolError("Unsupported server")

        capabilities = data.get("capabilities")

        if not isinstance(capabilities, list):
            raise ProtocolError("Missing capabilities")

        if not all(
            item in capabilities
            for item in ("health", "redirects", "intelligence")
        ):
            raise ProtocolError("Missing API capabilities")

        self.host_id = host_id

        return data

    async def diagnostics(self):
        _, data = await self.get("diagnostics")
        return validate_diagnostics(data)

    async def intelligence(self):
        _, data = await self.get("intelligence")

        if data.get("schema_version") != 1:
            raise ProtocolError(
                "Unsupported intelligence schema"
            )

        if not isinstance(data.get("redirects"), list):
            raise ProtocolError(
                "Invalid intelligence data"
            )

        return data
