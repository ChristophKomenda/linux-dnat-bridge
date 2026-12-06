import json
import unittest

from linux_dnat_bridge.config import parse_config
from linux_dnat_bridge.firewall.base import (
    CommandResult,
    FirewallError,
)
from linux_dnat_bridge.firewall.iptables import (
    IptablesBackend,
)
from linux_dnat_bridge.firewall.nftables import (
    NftablesBackend,
    INSPECT_COMMAND,
    TABLE,
    expected_commands,
    nft_runner,
    ownership_warnings,
    parse_snapshot,
)
from linux_dnat_bridge.firewall.resolver import (
    resolve_backend,
)


def config(backend="nftables", enabled=True):
    return parse_config({
        "schema_version": 1,
        "backend": backend,
        "redirects": [{
            "name": "legacy-device",
            "source": "192.168.10.30",
            "destination": "192.168.20.24",
            "protocol": "tcp",
            "port": 80,
            "enabled": enabled,
        }],
    })


def snapshot(*entries):
    return parse_snapshot(
        json.dumps({"nftables": list(entries)})
    )


def managed_table():
    return {
        "table": {
            "family": "ip",
            "name": TABLE,
        }
    }


def managed_chain():
    return {
        "chain": {
            "family": "ip",
            "table": TABLE,
            "name": "output",
            "type": "nat",
            "hook": "output",
            "prio": -100,
            "policy": "accept",
        }
    }


class NftablesTests(unittest.TestCase):

    def test_empty_snapshot(self):
        state = snapshot()
        self.assertFalse(state.chain_exists)
        self.assertEqual(state.managed_rules, ())

    def test_invalid_json(self):
        with self.assertRaises(FirewallError):
            parse_snapshot("{")

    def test_invalid_document(self):
        for value in ("[]", "null", "{}"):
            with self.subTest(value=value):
                with self.assertRaises(FirewallError):
                    parse_snapshot(value)

    def test_invalid_object(self):
        with self.assertRaises(FirewallError):
            snapshot("invalid")

    def test_invalid_object_payload(self):
        with self.assertRaises(FirewallError):
            snapshot({"table": []})

    def test_managed_table(self):
        state = snapshot(
            managed_table(),
            managed_chain(),
        )
        self.assertTrue(state.chain_exists)
        self.assertEqual(len(state.managed_rules), 2)

    def test_orphaned_managed_chain(self):
        with self.assertRaises(FirewallError):
            snapshot(managed_chain())

    def test_fresh_plan(self):
        plan = NftablesBackend().plan(
            config(),
            snapshot(),
        )
        self.assertEqual(len(plan.commands), 3)
        self.assertFalse(plan.executable)

    def test_existing_table_not_modified(self):
        plan = NftablesBackend().plan(
            config(),
            snapshot(managed_table()),
        )
        self.assertEqual(plan.commands, ())

    def test_external_output_chain(self):
        state = snapshot({
            "chain": {
                "family": "ip",
                "table": "nat",
                "name": "OUTPUT",
                "hook": "output",
            }
        })
        plan = NftablesBackend().plan(
            config(), state
        )
        self.assertEqual(plan.commands, ())
        self.assertTrue(any(
            "External" in item
            for item in plan.warnings
        ))

    def test_external_inet_chain(self):
        state = snapshot({
            "chain": {
                "family": "inet",
                "table": "filter",
                "name": "output",
                "hook": "output",
            }
        })
        self.assertEqual(
            len(state.output_rules), 1
        )

    def test_unrelated_ipv6_chain(self):
        state = snapshot({
            "chain": {
                "family": "ip6",
                "table": "filter",
                "hook": "output",
            }
        })
        self.assertEqual(state.output_rules, ())

    def test_disabled_rules(self):
        commands = expected_commands(
            config(enabled=False)
        )
        self.assertEqual(len(commands), 2)

    def test_rule_arguments(self):
        command = expected_commands(config())[-1]
        self.assertIn("192.168.10.30", command)
        self.assertIn("192.168.20.24", command)
        self.assertIn("dnat", command)

    def test_no_destructive_commands(self):
        for command in expected_commands(config()):
            for token in ("flush", "delete", "destroy"):
                self.assertNotIn(token, command)

    def test_foreign_rule_warning(self):
        state = snapshot(
            managed_table(),
            {
                "rule": {
                    "family": "ip",
                    "table": TABLE,
                    "chain": "output",
                }
            },
        )
        self.assertIn(
            "Unmanaged rule in reserved table",
            ownership_warnings(state),
        )

    def test_owned_rule_annotation(self):
        state = snapshot(
            managed_table(),
            managed_chain(),
            {
                "rule": {
                    "family": "ip",
                    "table": TABLE,
                    "chain": "output",
                    "comment": "linux-dnat-bridge:test",
                }
            },
        )
        self.assertEqual(
            ownership_warnings(state), ()
        )

    def test_unexpected_chain(self):
        chain = managed_chain()
        chain["chain"]["hook"] = "prerouting"

        state = snapshot(
            managed_table(), chain
        )

        self.assertTrue(
            ownership_warnings(state)
        )

    def test_runner_rejects_mutation(self):
        with self.assertRaises(FirewallError):
            nft_runner(("nft", "flush", "ruleset"))

    def test_inspection_success(self):
        calls = []

        def runner(argv):
            calls.append(argv)
            return CommandResult(
                0, '{"nftables":[]}', ""
            )

        state = NftablesBackend(runner).inspect()

        self.assertFalse(state.chain_exists)
        self.assertEqual(
            calls, [INSPECT_COMMAND]
        )

    def test_inspection_failure(self):
        def runner(argv):
            return CommandResult(
                1, "", "Permission denied"
            )

        with self.assertRaises(FirewallError):
            NftablesBackend(runner).inspect()

    def test_wrong_backend(self):
        with self.assertRaises(FirewallError):
            NftablesBackend().plan(
                config("iptables"),
                snapshot(),
            )


class ResolverTests(unittest.TestCase):

    def test_auto_prefers_iptables(self):
        backend = resolve_backend(
            "auto",
            which=lambda name: "/usr/bin/" + name,
        )
        self.assertIsInstance(
            backend, IptablesBackend
        )

    def test_auto_nftables_fallback(self):
        backend = resolve_backend(
            "auto",
            which=lambda name: (
                "/usr/bin/nft"
                if name == "nft" else None
            ),
        )
        self.assertIsInstance(
            backend, NftablesBackend
        )

    def test_explicit_nftables(self):
        backend = resolve_backend(
            "nftables",
            which=lambda name: "/usr/bin/" + name,
        )
        self.assertIsInstance(
            backend, NftablesBackend
        )

    def test_missing_backend(self):
        with self.assertRaises(FirewallError):
            resolve_backend(
                "auto",
                which=lambda name: None,
            )

    def test_explicit_backend_missing(self):
        for name in ("iptables", "nftables"):
            with self.subTest(name=name):
                with self.assertRaises(FirewallError):
                    resolve_backend(
                        name,
                        which=lambda value: None,
                    )

    def test_unknown_backend(self):
        with self.assertRaises(FirewallError):
            resolve_backend("unknown")
