import copy
import unittest

from linux_dnat_bridge.config import ConfigError, parse_config


def example():
    return {
        "schema_version": 1,
        "backend": "auto",
        "redirects": [
            {
                "name": "iot-device",
                "source": "192.168.10.30",
                "destination": "192.168.20.24",
                "port": 80,
            }
        ],
    }


class ConfigurationTests(unittest.TestCase):

    def test_valid(self):
        config = parse_config(example())
        self.assertEqual(len(config.redirects), 1)
        self.assertEqual(config.redirects[0].protocol, "tcp")

    def test_backends(self):
        for backend in ("auto", "iptables", "nftables"):
            data = example()
            data["backend"] = backend
            self.assertEqual(parse_config(data).backend, backend)

    def test_invalid_backend(self):
        data = example()
        data["backend"] = "invalid"
        with self.assertRaises(ConfigError):
            parse_config(data)

    def test_invalid_version(self):
        for value in (0, 2, True, "1"):
            with self.subTest(value=value):
                data = example()
                data["schema_version"] = value
                with self.assertRaises(ConfigError):
                    parse_config(data)

    def test_invalid_addresses(self):
        for address in (
            "8.8.8.8",
            "127.0.0.1",
            "224.0.0.1",
            "169.254.1.1",
            "invalid",
            "::1",
        ):
            with self.subTest(address=address):
                data = example()
                data["redirects"][0]["destination"] = address
                with self.assertRaises(ConfigError):
                    parse_config(data)

    def test_invalid_ports(self):
        for port in (0, -1, 65536, True, "80"):
            with self.subTest(port=port):
                data = example()
                data["redirects"][0]["port"] = port
                with self.assertRaises(ConfigError):
                    parse_config(data)

    def test_self_redirect(self):
        data = example()
        rule = data["redirects"][0]
        rule["destination"] = rule["source"]
        with self.assertRaises(ConfigError):
            parse_config(data)

    def test_invalid_protocol(self):
        data = example()
        data["redirects"][0]["protocol"] = "icmp"
        with self.assertRaises(ConfigError):
            parse_config(data)

    def test_duplicate_name(self):
        data = example()
        data["redirects"].append(
            copy.deepcopy(data["redirects"][0])
        )
        with self.assertRaises(ConfigError):
            parse_config(data)

    def test_conflicting_redirect(self):
        data = example()
        rule = copy.deepcopy(data["redirects"][0])
        rule["name"] = "second"
        data["redirects"].append(rule)
        with self.assertRaises(ConfigError):
            parse_config(data)

    def test_redirect_chain(self):
        data = example()
        data["redirects"].append({
            "name": "second",
            "source": "192.168.20.24",
            "destination": "192.168.30.24",
            "port": 80,
        })
        with self.assertRaises(ConfigError):
            parse_config(data)

    def test_disabled_redirect(self):
        data = example()
        data["redirects"][0]["enabled"] = False
        self.assertFalse(
            parse_config(data).redirects[0].enabled
        )

    def test_unknown_field(self):
        data = example()
        data["unknown"] = True
        with self.assertRaises(ConfigError):
            parse_config(data)

    def test_invalid_name(self):
        data = example()
        data["redirects"][0]["name"] = "../invalid"
        with self.assertRaises(ConfigError):
            parse_config(data)

    def test_invalid_enabled(self):
        data = example()
        data["redirects"][0]["enabled"] = "true"
        with self.assertRaises(ConfigError):
            parse_config(data)

    def test_empty_configuration(self):
        data = example()
        data["redirects"] = []
        self.assertEqual(parse_config(data).redirects, ())


if __name__ == "__main__":
    unittest.main()
