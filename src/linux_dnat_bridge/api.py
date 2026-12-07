"""Authenticated, read-only diagnostics snapshot API."""

import argparse
import hmac
import json
import math
import os
import re
import signal
import time
import uuid

from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from . import __version__
from .transport import (
    SecureDiagnosticsServer,
    create_tls_context,
    validate_transport,
)
from .intelligence import analyze, historical_report

API_VERSION = 1
MAX_SNAPSHOT_BYTES = 2 * 1024 * 1024

STATUSES = {
    "both_reachable",
    "alias_unreachable",
    "direct_unreachable",
    "both_unreachable",
    "unsupported_udp",
}


def envelope(host_id, data):
    return {
        "api_version": API_VERSION,
        "host_id": host_id,
        "data": data,
    }


def validate_host_id(value):
    return str(uuid.UUID(value))


def validate_token(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{32,256}", value
    ):
        raise ValueError("Invalid API token")
    return value


def load_snapshot(path):
    with Path(path).open("rb") as handle:
        raw = handle.read(MAX_SNAPSHOT_BYTES + 1)

    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("Snapshot too large")

    report = json.loads(raw)

    if not isinstance(report, dict):
        raise ValueError("Invalid snapshot")

    if type(report.get("schema_version")) is not int:
        raise ValueError("Invalid schema version")

    if report["schema_version"] != 1:
        raise ValueError("Unsupported snapshot schema")

    observed_at = report.get("observed_at")

    if (
        type(observed_at) not in (int, float)
        or not math.isfinite(observed_at)
        or observed_at <= 0
        or observed_at > time.time() + 60
    ):
        raise ValueError("Invalid observation timestamp")

    redirects = report.get("redirects")

    if not isinstance(redirects, list) or len(redirects) > 256:
        raise ValueError("Invalid redirects")

    sanitized = []
    names = set()

    for item in redirects:
        if not isinstance(item, dict):
            raise ValueError("Invalid redirect")

        name = item.get("name")
        status = item.get("status")

        if not isinstance(name, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name
        ):
            raise ValueError("Invalid redirect name")

        if name in names:
            raise ValueError("Duplicate redirect name")

        if not isinstance(status, str) or status not in STATUSES:
            raise ValueError("Invalid redirect status")

        names.add(name)

        entry = {"name": name, "status": status}

        expected = {
            "both_reachable": (True, True),
            "alias_unreachable": (True, False),
            "direct_unreachable": (False, True),
            "both_unreachable": (False, False),
        }

        for index, side in enumerate(("direct", "alias")):
            if status == "unsupported_udp":
                if side in item:
                    raise ValueError("Unexpected UDP observation")
                continue

            endpoint = item.get(side)

            if not isinstance(endpoint, dict):
                raise ValueError("Missing endpoint")

            endpoint_status = endpoint.get("status")

            if endpoint_status not in (
                "reachable", "timeout",
                "refused", "network_error"
            ):
                raise ValueError("Invalid endpoint status")

            reachable = endpoint_status == "reachable"

            if reachable != expected[status][index]:
                raise ValueError("Inconsistent endpoint status")

            latency = endpoint.get("latency_ms")

            if reachable:
                if (
                    type(latency) not in (int, float)
                    or not math.isfinite(latency)
                    or latency < 0
                ):
                    raise ValueError("Invalid latency")
            elif latency is not None:
                raise ValueError("Unexpected latency")

            entry[side] = {
                "status": endpoint_status,
                "latency_ms": latency,
            }

        sanitized.append(entry)

    return {
        "schema_version": 1,
        "observed_at": observed_at,
        "redirects": sanitized,
    }


def summarize(report, stale_after=300, now=None):
    now = time.time() if now is None else now
    age = max(0, now - report["observed_at"])
    redirects = report["redirects"]

    monitored = [
        r for r in redirects
        if r["status"] != "unsupported_udp"
    ]

    healthy = sum(
        r["status"] == "both_reachable"
        for r in monitored
    )

    failed = len(monitored) - healthy

    if age > stale_after:
        status = "stale"
    elif not monitored:
        status = "unknown"
    elif failed:
        status = "degraded"
    else:
        status = "healthy"

    return {
        "status": status,
        "observed_at": report["observed_at"],
        "snapshot_age_seconds": round(age, 2),
        "redirect_count": len(redirects),
        "monitored_count": len(monitored),
        "healthy_count": healthy,
        "failed_count": failed,
        "unsupported_count": len(redirects) - len(monitored),
    }


class DiagnosticsServer(HTTPServer):
    allow_reuse_address = True

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(5)
        return connection, address


def make_handler(snapshot_path, host_id, token, stale_after=300, history_path=None):
    host_id = validate_host_id(host_id)
    token = validate_token(token)
    expected_auth = ("Bearer " + token).encode("ascii")

    class Handler(BaseHTTPRequestHandler):
        server_version = "DNATBridgeAPI"
        sys_version = ""

        def log_message(self, *_args):
            pass

        def send_json(self, status, data):
            payload = json.dumps(
                data, allow_nan=False,
                separators=(",", ":")
            ).encode("utf-8")

            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Connection", "close")

            if status == 401:
                self.send_header("WWW-Authenticate", "Bearer")

            if status == 405:
                self.send_header("Allow", "GET")

            self.end_headers()
            self.close_connection = True
            self.wfile.write(payload)

        def authorized(self):
            values = self.headers.get_all("Authorization", [])

            if len(values) != 1:
                return False

            return hmac.compare_digest(
                values[0].encode("utf-8"),
                expected_auth,
            )

        def do_GET(self):
            if not self.authorized():
                return self.send_json(
                    401, {"error": "unauthorized"}
                )

            if self.path == "/api/v1/info":
                return self.send_json(200, envelope(host_id, {
                    "product": "linux-dnat-bridge",
                    "software_version": __version__,
                    "read_only": True,
                    "capabilities": [
                        "snapshot",
                        "health",
                        "redirects",
                        "history",
                        "intelligence",
                    ],
                }))

            if self.path not in {
                "/api/v1/health",
                "/api/v1/redirects",
                "/api/v1/diagnostics",
                "/api/v1/history",
                "/api/v1/intelligence",
            }:
                return self.send_json(
                    404, {"error": "not_found"}
                )

            try:
                report = load_snapshot(snapshot_path)
            except (OSError, ValueError, TypeError, OverflowError):
                return self.send_json(
                    503, {"error": "snapshot_unavailable"}
                )

            health = summarize(report, stale_after)

            if self.path == "/api/v1/health":
                data = health
            elif self.path == "/api/v1/redirects":
                data = {
                    "observed_at": report["observed_at"],
                    "stale": health["status"] == "stale",
                    "redirects": report["redirects"],
                }
            elif self.path == "/api/v1/history":
                data = historical_report(report, history_path)
            elif self.path == "/api/v1/intelligence":
                data = analyze(
                    report, history_path,
                    stale=health["status"] == "stale",
                )
            else:
                data = {
                    "health": health,
                    "redirects": report["redirects"],
                }

            return self.send_json(200, envelope(host_id, data))

        def reject_method(self):
            return self.send_json(
                405, {"error": "method_not_allowed"}
            )

        do_POST = reject_method
        do_PUT = reject_method
        do_PATCH = reject_method
        do_DELETE = reject_method
        do_HEAD = reject_method
        do_OPTIONS = reject_method
        do_TRACE = reject_method
        do_CONNECT = reject_method

    return Handler


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--host-id", required=True)
    parser.add_argument("--history", type=Path)
    parser.add_argument("--port", type=int, default=9110)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--allow-remote", action="store_true")
    parser.add_argument("--tls-cert", type=Path)
    parser.add_argument("--tls-key", type=Path)
    parser.add_argument("--max-connections", type=int, default=8)
    parser.add_argument("--connection-timeout", type=int, default=5)
    parser.add_argument("--stale-after", type=int, default=300)
    args = parser.parse_args(argv)

    if not 1 <= args.port <= 65535:
        parser.error("Invalid port")

    if not 1 <= args.stale_after <= 86400:
        parser.error("Invalid stale threshold")

    try:
        handler = make_handler(
            args.snapshot,
            args.host_id,
            os.environ.get("DNAT_BRIDGE_API_TOKEN"),
            args.stale_after,
            history_path=args.history,
        )
    except (ValueError, TypeError):
        parser.error("Invalid API configuration")

    try:
        bind = validate_transport(
            args.bind,
            args.tls_cert,
            args.tls_key,
            args.allow_remote,
        )

        tls_context = (
            create_tls_context(
                args.tls_cert,
                args.tls_key,
            )
            if args.tls_cert else None
        )

        server = SecureDiagnosticsServer(
            (bind, args.port),
            handler,
            tls_context=tls_context,
            max_connections=args.max_connections,
            connection_timeout=args.connection_timeout,
        )

    except (ValueError, OSError):
        parser.error("Invalid or unavailable API transport")

    def terminate(_signum, _frame):
        raise KeyboardInterrupt

    previous_handler = signal.signal(
        signal.SIGTERM,
        terminate,
    )

    try:
        with server:
            server.serve_forever(
                poll_interval=0.25
            )
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(
            signal.SIGTERM,
            previous_handler,
        )


if __name__ == "__main__":
    main()
