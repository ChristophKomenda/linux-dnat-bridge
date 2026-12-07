"""Independent client and response contract tests."""

import importlib
import sys
import types
import unittest
import uuid

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

PACKAGE = "custom_components.linux_dnat_bridge"

# Load the independent client without executing HA setup.
package = types.ModuleType(PACKAGE)

package.__path__ = [
    str(
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "linux_dnat_bridge"
    )
]

sys.modules[PACKAGE] = package

api = importlib.import_module(PACKAGE + ".api")

HOST = str(uuid.UUID(int=42))


class ContractTests(unittest.TestCase):

    def test_https_url(self):
        self.assertEqual(
            api.normalize_url("https://bridge.local:9110/"),
            "https://bridge.local:9110",
        )

    def test_plaintext_rejected(self):
        with self.assertRaises(api.ProtocolError):
            api.normalize_url("http://bridge.local:9110")

    def test_url_credentials_rejected(self):
        with self.assertRaises(api.ProtocolError):
            api.normalize_url("https://user:pass@bridge.local")

    def test_arbitrary_path_rejected(self):
        with self.assertRaises(api.ProtocolError):
            api.normalize_url("https://bridge.local/other")

    def test_query_rejected(self):
        with self.assertRaises(api.ProtocolError):
            api.normalize_url("https://bridge.local?a=1")

    def test_weak_token_rejected(self):
        with self.assertRaises(api.ProtocolError):
            api.validate_token("weak")

    def test_valid_envelope(self):
        host, data = api.validate_envelope({
            "api_version": 1,
            "host_id": HOST,
            "data": {},
        })

        self.assertEqual(host, HOST)
        self.assertEqual(data, {})

    def test_wrong_version(self):
        with self.assertRaises(api.ProtocolError):
            api.validate_envelope({
                "api_version": 2,
                "host_id": HOST,
                "data": {},
            })

    def test_changed_identity(self):
        with self.assertRaises(api.ProtocolError):
            api.validate_envelope(
                {
                    "api_version": 1,
                    "host_id": HOST,
                    "data": {},
                },
                str(uuid.UUID(int=43)),
            )

    def test_invalid_identity(self):
        with self.assertRaises(api.ProtocolError):
            api.validate_envelope({
                "api_version": 1,
                "host_id": "invalid",
                "data": {},
            })

    def test_boolean_not_numeric(self):
        self.assertFalse(api.is_number(True))

    def test_nonfinite_values_rejected(self):
        self.assertFalse(api.is_number(float("inf")))
        self.assertFalse(api.is_number(float("nan")))

    def test_missing_diagnostics(self):
        with self.assertRaises(api.ProtocolError):
            api.validate_diagnostics({})


class ClientTests(unittest.IsolatedAsyncioTestCase):

    def make_client(self, status, body=b"{}"):
        session = MagicMock()
        response = MagicMock()
        response.status = status

        async def chunks():
            yield body

        response.content.iter_chunked.return_value = chunks()

        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=response)
        context.__aexit__ = AsyncMock(return_value=False)

        session.get.return_value = context

        client = api.BridgeClient(
            session,
            "https://bridge.local:9110",
            "a" * 48,
        )

        return client, session

    async def test_authentication_failure(self):
        client, _ = self.make_client(401)

        with self.assertRaises(api.AuthenticationError):
            await client.info()

    async def test_service_unavailable(self):
        client, _ = self.make_client(503)

        with self.assertRaises(api.ConnectionError):
            await client.info()

    async def test_redirect_not_followed(self):
        client, session = self.make_client(302)

        with self.assertRaises(api.ConnectionError):
            await client.info()

        self.assertFalse(
            session.get.call_args.kwargs["allow_redirects"]
        )

    async def test_tls_verification_enabled(self):
        client, session = self.make_client(503)

        with self.assertRaises(api.ConnectionError):
            await client.info()

        self.assertTrue(
            session.get.call_args.kwargs["ssl"]
        )

    async def test_mutation_endpoint_rejected(self):
        client, session = self.make_client(200)

        with self.assertRaises(api.ProtocolError):
            await client.get("apply")

        session.get.assert_not_called()

    async def test_invalid_json_rejected(self):
        client, _ = self.make_client(
            200,
            b"invalid json",
        )

        with self.assertRaises(api.ProtocolError):
            await client.info()

    async def test_oversized_response_rejected(self):
        client, _ = self.make_client(
            200,
            b"x" * (api.MAX_RESPONSE_BYTES + 1),
        )

        with self.assertRaises(api.ProtocolError):
            await client.info()


if __name__ == "__main__":
    unittest.main()
