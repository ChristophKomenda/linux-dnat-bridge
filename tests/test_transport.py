import http.client
import json
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import time
import unittest
import uuid

from pathlib import Path

from linux_dnat_bridge.api import make_handler
from linux_dnat_bridge.transport import (
    SecureDiagnosticsServer,
    create_tls_context,
    validate_transport,
)


TOKEN = "a" * 48
HOST_ID = str(uuid.UUID(int=42))


class TransportPolicyTests(unittest.TestCase):

    def test_loopback_default(self):
        self.assertEqual(
            validate_transport("127.0.0.1"),
            "127.0.0.1",
        )

    def test_remote_requires_opt_in(self):
        with self.assertRaises(ValueError):
            validate_transport(
                "192.168.10.20",
                "cert.pem",
                "key.pem",
            )

    def test_remote_plaintext_rejected(self):
        with self.assertRaises(ValueError):
            validate_transport(
                "192.168.10.20",
                allow_remote=True,
            )

    def test_remote_tls_accepted(self):
        self.assertEqual(
            validate_transport(
                "192.168.10.20",
                "cert.pem",
                "key.pem",
                allow_remote=True,
            ),
            "192.168.10.20",
        )

    def test_incomplete_certificate_pair(self):
        with self.assertRaises(ValueError):
            validate_transport(
                "127.0.0.1",
                certificate="cert.pem",
            )

    def test_incomplete_key_pair(self):
        with self.assertRaises(ValueError):
            validate_transport(
                "127.0.0.1",
                private_key="key.pem",
            )

    def test_wildcard_rejected(self):
        with self.assertRaises(ValueError):
            validate_transport(
                "0.0.0.0",
                "cert.pem",
                "key.pem",
                allow_remote=True,
            )

    def test_hostname_rejected(self):
        with self.assertRaises(ValueError):
            validate_transport("localhost")

    def test_multicast_rejected(self):
        with self.assertRaises(ValueError):
            validate_transport(
                "224.0.0.1",
                "cert.pem",
                "key.pem",
                allow_remote=True,
            )

    def test_invalid_address(self):
        with self.assertRaises(ValueError):
            validate_transport("invalid")

    def test_ipv6_outside_scope(self):
        with self.assertRaises(ValueError):
            validate_transport("::1")

    def test_invalid_connection_limit(self):
        with self.assertRaises(ValueError):
            SecureDiagnosticsServer(
                ("127.0.0.1", 0),
                make_handler("unused", HOST_ID, TOKEN),
                max_connections=0,
            )

    def test_invalid_timeout(self):
        with self.assertRaises(ValueError):
            SecureDiagnosticsServer(
                ("127.0.0.1", 0),
                make_handler("unused", HOST_ID, TOKEN),
                connection_timeout=31,
            )

    def test_server_rejects_remote_plaintext(self):
        with self.assertRaises(ValueError):
            SecureDiagnosticsServer(
                ("192.168.10.20", 0),
                make_handler("unused", HOST_ID, TOKEN),
            )


class ServerTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.path = Path(self.temp.name)
        self.snapshot = self.path / "snapshot.json"

        self.snapshot.write_text(json.dumps({
            "schema_version": 1,
            "observed_at": time.time(),
            "redirects": [],
        }))

        self.handler = make_handler(
            self.snapshot,
            HOST_ID,
            TOKEN,
        )

    def start_server(
        self,
        tls_context=None,
        max_connections=8,
    ):
        server = SecureDiagnosticsServer(
            ("127.0.0.1", 0),
            self.handler,
            tls_context=tls_context,
            max_connections=max_connections,
            connection_timeout=2,
        )

        thread = threading.Thread(
            target=server.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        )

        thread.start()

        def cleanup():
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

        self.addCleanup(cleanup)
        return server

    def request(
        self,
        server,
        token=TOKEN,
        context=None,
    ):
        cls = (
            http.client.HTTPSConnection
            if context is not None
            else http.client.HTTPConnection
        )

        kwargs = (
            {"context": context}
            if context is not None
            else {}
        )

        connection = cls(
            "127.0.0.1",
            server.server_port,
            timeout=3,
            **kwargs,
        )

        headers = {}

        if token is not None:
            headers["Authorization"] = (
                "Bearer " + token
            )

        try:
            connection.request(
                "GET",
                "/api/v1/info",
                headers=headers,
            )

            response = connection.getresponse()

            return (
                response.status,
                json.loads(response.read()),
            )

        finally:
            connection.close()

    def test_local_http_compatibility(self):
        server = self.start_server()

        status, body = self.request(server)

        self.assertEqual(status, 200)
        self.assertEqual(body["host_id"], HOST_ID)

    def test_auth_required(self):
        server = self.start_server()

        status, _ = self.request(
            server,
            token=None,
        )

        self.assertEqual(status, 401)

    def test_connection_capacity_recovers(self):
        server = self.start_server(
            max_connections=1,
        )

        for _ in range(3):
            status, _ = self.request(server)
            self.assertEqual(status, 200)

            deadline = time.monotonic() + 2

            while time.monotonic() < deadline:
                if server.slots.acquire(False):
                    server.slots.release()
                    break
                time.sleep(0.01)
            else:
                self.fail("Connection slot not released")

    def test_saturated_server_rejects_connection(self):
        server = self.start_server(
            max_connections=1,
        )

        first = socket.create_connection(
            ("127.0.0.1", server.server_port),
            timeout=2,
        )

        self.addCleanup(first.close)

        deadline = time.monotonic() + 1

        while time.monotonic() < deadline:
            if not server.slots.acquire(False):
                break

            server.slots.release()
            time.sleep(0.01)
        else:
            self.fail("Connection was not registered")

        with socket.create_connection(
            ("127.0.0.1", server.server_port),
            timeout=2,
        ) as second:
            try:
                result = second.recv(1)
            except ConnectionResetError:
                result = b""

            self.assertEqual(result, b"")

        first.close()

    @unittest.skipUnless(
        shutil.which("openssl"),
        "OpenSSL CLI required for TLS fixtures",
    )
    def test_verified_tls_and_authentication(self):
        certificate = self.path / "cert.pem"
        private_key = self.path / "key.pem"

        subprocess.run(
            [
                "openssl", "req",
                "-x509",
                "-newkey", "rsa:2048",
                "-nodes",
                "-days", "1",
                "-subj", "/CN=localhost",
                "-addext",
                "subjectAltName=IP:127.0.0.1,DNS:localhost",
                "-keyout", str(private_key),
                "-out", str(certificate),
            ],
            check=True,
            capture_output=True,
        )

        context = create_tls_context(
            certificate,
            private_key,
        )

        self.assertEqual(
            context.minimum_version,
            ssl.TLSVersion.TLSv1_2,
        )

        server = self.start_server(
            tls_context=context,
        )

        trusted = ssl.create_default_context(
            cafile=str(certificate)
        )

        status, body = self.request(
            server,
            context=trusted,
        )

        self.assertEqual(status, 200)
        self.assertEqual(body["host_id"], HOST_ID)

        status, _ = self.request(
            server,
            token=None,
            context=trusted,
        )

        self.assertEqual(status, 401)

        untrusted = ssl.create_default_context()

        with self.assertRaises(
            ssl.SSLCertVerificationError
        ):
            self.request(
                server,
                context=untrusted,
            )

    def test_invalid_certificate_rejected(self):
        with self.assertRaises(OSError):
            create_tls_context(
                self.path / "missing-cert.pem",
                self.path / "missing-key.pem",
            )


if __name__ == "__main__":
    unittest.main()
