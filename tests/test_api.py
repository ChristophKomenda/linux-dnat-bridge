import http.client
import json
import tempfile
import threading
import time
import unittest
import uuid

from pathlib import Path

from linux_dnat_bridge.api import (
    DiagnosticsServer,
    load_snapshot,
    make_handler,
    summarize,
    validate_token,
)
from linux_dnat_bridge.collector import write_snapshot


TOKEN = "a" * 48
HOST_ID = str(uuid.UUID(int=42))


class ApiTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "snapshot.json"

        self.report = {
            "schema_version": 1,
            "observed_at": time.time(),
            "redirects": [{
                "name": "test",
                "status": "both_reachable",
                "direct": {
                    "address": "192.168.10.20",
                    "port": 80,
                    "status": "reachable",
                    "latency_ms": 1.5,
                },
                "alias": {
                    "address": "192.168.10.21",
                    "port": 80,
                    "status": "reachable",
                    "latency_ms": 2.0,
                },
            }],
        }

        write_snapshot(self.path, self.report)

        self.server = DiagnosticsServer(
            ("127.0.0.1", 0),
            make_handler(self.path, HOST_ID, TOKEN),
        )

        self.thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True,
        )
        self.thread.start()
        self.addCleanup(self.stop_server)

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, path, token=TOKEN, method="GET"):
        connection = http.client.HTTPConnection(
            "127.0.0.1",
            self.server.server_port,
            timeout=3,
        )
        headers = {}

        if token is not None:
            headers["Authorization"] = "Bearer " + token

        try:
            connection.request(method, path, headers=headers)
            response = connection.getresponse()
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
        finally:
            connection.close()

    def test_info(self):
        status, body = self.request("/api/v1/info")
        self.assertEqual(status, 200)
        self.assertEqual(body["api_version"], 1)
        self.assertEqual(body["host_id"], HOST_ID)
        self.assertTrue(body["data"]["read_only"])


    def test_intelligence_endpoint(self):
        status, body = self.request("/api/v1/intelligence")

        self.assertEqual(status, 200)
        self.assertEqual(body["api_version"], 1)
        self.assertEqual(body["host_id"], HOST_ID)

        data = body["data"]

        self.assertEqual(data["history_status"], "disabled")
        self.assertEqual(data["summary"]["healthy_count"], 1)

    def test_history_endpoint(self):
        status, body = self.request("/api/v1/history")

        self.assertEqual(status, 200)
        self.assertEqual(body["data"]["observations"], [])

    def test_intelligence_auth_required(self):
        self.assertEqual(
            self.request("/api/v1/intelligence", None)[0],
            401,
        )

    def test_history_auth_required(self):
        self.assertEqual(
            self.request("/api/v1/history", None)[0],
            401,
        )

    def test_history_mutation_rejected(self):
        self.assertEqual(
            self.request(
                "/api/v1/history", method="DELETE"
            )[0],
            405,
        )

    def test_intelligence_stale(self):
        self.report["observed_at"] -= 3600

        write_snapshot(self.path, self.report)

        status, body = self.request("/api/v1/intelligence")

        self.assertEqual(status, 200)
        self.assertEqual(
            body["data"]["summary"]["stale_count"], 1
        )

    def test_missing_auth(self):
        self.assertEqual(
            self.request("/api/v1/info", None)[0], 401
        )

    def test_invalid_auth(self):
        self.assertEqual(
            self.request("/api/v1/info", "wrong")[0], 401
        )

    def test_health(self):
        status, body = self.request("/api/v1/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["data"]["status"], "healthy")
        self.assertEqual(body["data"]["healthy_count"], 1)

    def test_redirects(self):
        status, body = self.request("/api/v1/redirects")
        self.assertEqual(status, 200)
        self.assertEqual(
            body["data"]["redirects"][0]["name"], "test"
        )

    def test_diagnostics(self):
        status, body = self.request("/api/v1/diagnostics")
        self.assertEqual(status, 200)
        self.assertIn("health", body["data"])
        self.assertIn("redirects", body["data"])

    def test_address_redaction(self):
        _, body = self.request("/api/v1/diagnostics")
        self.assertNotIn("192.168.", json.dumps(body))

    def test_unknown_route(self):
        self.assertEqual(
            self.request("/api/v1/apply")[0], 404
        )

    def test_mutation_rejected(self):
        original = self.path.read_bytes()

        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with self.subTest(method=method):
                self.assertEqual(
                    self.request(
                        "/api/v1/diagnostics", method=method
                    )[0], 405
                )

        self.assertEqual(self.path.read_bytes(), original)

    def test_missing_snapshot(self):
        self.path.unlink()
        self.assertEqual(
            self.request("/api/v1/health")[0], 503
        )

    def test_malformed_snapshot(self):
        self.path.write_text("invalid json")
        self.assertEqual(
            self.request("/api/v1/health")[0], 503
        )

    def test_future_timestamp(self):
        self.report["observed_at"] = time.time() + 3600
        write_snapshot(self.path, self.report)
        self.assertEqual(
            self.request("/api/v1/health")[0], 503
        )

    def test_stale_snapshot(self):
        self.report["observed_at"] -= 3600
        write_snapshot(self.path, self.report)
        _, body = self.request("/api/v1/health")
        self.assertEqual(body["data"]["status"], "stale")

    def test_duplicate_identity(self):
        self.report["redirects"] *= 2
        write_snapshot(self.path, self.report)
        self.assertEqual(
            self.request("/api/v1/health")[0], 503
        )

    def test_inconsistent_status(self):
        self.report["redirects"][0]["status"] = "both_unreachable"
        write_snapshot(self.path, self.report)
        self.assertEqual(
            self.request("/api/v1/health")[0], 503
        )

    def test_degraded(self):
        redirect = self.report["redirects"][0]
        redirect["status"] = "alias_unreachable"
        redirect["alias"]["status"] = "timeout"
        redirect["alias"]["latency_ms"] = None

        write_snapshot(self.path, self.report)
        _, body = self.request("/api/v1/health")

        self.assertEqual(body["data"]["status"], "degraded")
        self.assertEqual(body["data"]["failed_count"], 1)

    def test_unsupported_udp(self):
        self.report["redirects"] = [{
            "name": "udp",
            "status": "unsupported_udp",
        }]
        write_snapshot(self.path, self.report)

        _, body = self.request("/api/v1/health")

        self.assertEqual(body["data"]["status"], "unknown")
        self.assertEqual(body["data"]["unsupported_count"], 1)

    def test_empty_snapshot(self):
        self.report["redirects"] = []
        write_snapshot(self.path, self.report)
        _, body = self.request("/api/v1/health")
        self.assertEqual(body["data"]["status"], "unknown")

    def test_weak_token_rejected(self):
        with self.assertRaises(ValueError):
            validate_token("weak")

    def test_atomic_snapshot(self):
        self.assertEqual(load_snapshot(self.path)["schema_version"], 1)
        self.assertEqual(list(self.path.parent.glob(".diagnostics-*")), [])

    def test_api_does_not_modify_snapshot(self):
        before = self.path.stat().st_mtime_ns
        self.request("/api/v1/diagnostics")
        self.assertEqual(before, self.path.stat().st_mtime_ns)


if __name__ == "__main__":
    unittest.main()
