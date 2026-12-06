import unittest

from linux_dnat_bridge.config import parse_config
from linux_dnat_bridge.firewall.base import (
    CommandResult,
    FirewallError,
)
from linux_dnat_bridge.firewall.iptables import (
    CHAIN,
    PREFIX,
    IptablesBackend,
    detect_drift,
    expected_hook,
    expected_rules,
    owned_rule,
    parse_snapshot,
    rule_arguments,
)
from linux_dnat_bridge.firewall.runner import (
    read_only_runner,
)


EMPTY_FIREWALL = """
-P PREROUTING ACCEPT
-P INPUT ACCEPT
-P OUTPUT ACCEPT
-P POSTROUTING ACCEPT
-N DOCKER
-A OUTPUT -j DOCKER
"""


def config(enabled=True):
    return parse_config({
        "schema_version": 1,
        "backend": "iptables",
        "redirects": [{
            "name": "legacy-device",
            "source": "192.168.10.30",
            "destination": "192.168.20.24",
            "protocol": "tcp",
            "port": 80,
            "enabled": enabled,
        }],
    })


class FirewallTests(unittest.TestCase):

    def test_empty_snapshot(self):
        snapshot = parse_snapshot(EMPTY_FIREWALL)
        self.assertFalse(snapshot.chain_exists)
        self.assertEqual(snapshot.managed_rules, ())
        self.assertEqual(len(snapshot.output_rules), 1)

    def test_chain_detection(self):
        snapshot = parse_snapshot(
            EMPTY_FIREWALL + f"\n-N {CHAIN}\n"
        )
        self.assertTrue(snapshot.chain_exists)

    def test_rule_arguments(self):
        args = rule_arguments(config().redirects[0])
        self.assertIn("192.168.10.30/32", args)
        self.assertIn("192.168.20.24", args)
        self.assertIn("DNAT", args)
        self.assertIn("80", args)

    def test_rule_owner(self):
        self.assertTrue(owned_rule(
            '-A LDB_OUTPUT -m comment '
            '--comment "linux-dnat-bridge:device"'
        ))

    def test_foreign_rule(self):
        self.assertFalse(owned_rule(
            "-A LDB_OUTPUT -j ACCEPT"
        ))

    def test_fresh_plan(self):
        backend = IptablesBackend()
        snapshot = parse_snapshot(EMPTY_FIREWALL)
        plan = backend.plan(config(), snapshot)
        self.assertEqual(len(plan.commands), 3)
        self.assertEqual(
            plan.commands[0],
            (*PREFIX, "-N", CHAIN),
        )
        self.assertFalse(plan.executable)

    def test_disabled_rules(self):
        backend = IptablesBackend()
        snapshot = parse_snapshot(EMPTY_FIREWALL)
        plan = backend.plan(config(False), snapshot)
        self.assertEqual(len(plan.commands), 2)

    def test_plan_never_flushes(self):
        plan = IptablesBackend().plan(
            config(),
            parse_snapshot(EMPTY_FIREWALL),
        )
        for command in plan.commands:
            self.assertNotIn("-F", command)
            self.assertNotIn("-X", command)
            self.assertNotIn("DOCKER", command)
            self.assertNotIn("PREROUTING", command)

    def test_existing_chain_is_not_modified(self):
        snapshot = parse_snapshot(
            EMPTY_FIREWALL + f"\n-N {CHAIN}\n"
        )
        plan = IptablesBackend().plan(
            config(), snapshot
        )
        self.assertEqual(plan.commands, ())

    def test_foreign_chain_rule_warning(self):
        snapshot = parse_snapshot(
            EMPTY_FIREWALL
            + f"\n-N {CHAIN}\n"
            + f"-A {CHAIN} -j ACCEPT\n"
        )
        plan = IptablesBackend().plan(
            config(), snapshot
        )
        self.assertTrue(any(
            "Unmanaged rules" in warning
            for warning in plan.warnings
        ))

    def test_foreign_chain_reference_warning(self):
        snapshot = parse_snapshot(
            EMPTY_FIREWALL
            + f"\n-N {CHAIN}\n"
            + f"-A PREROUTING -j {CHAIN}\n"
        )
        plan = IptablesBackend().plan(
            config(), snapshot
        )
        self.assertEqual(plan.commands, ())
        self.assertTrue(any(
            "Unexpected reference" in warning
            for warning in plan.warnings
        ))

    def test_drift_missing_chain(self):
        warnings = detect_drift(
            config(),
            parse_snapshot(EMPTY_FIREWALL),
        )
        self.assertIn(
            "Managed chain is missing",
            warnings,
        )

    def test_matching_rules(self):
        data = config()

        raw = (
            EMPTY_FIREWALL
            + f"\n-N {CHAIN}\n"
            + "\n".join(
                " ".join(rule)
                for rule in expected_rules(data)
            )
            + "\n"
            + " ".join(expected_hook())
        )

        self.assertEqual(
            detect_drift(data, parse_snapshot(raw)),
            (),
        )

    def test_inspection_success(self):
        calls = []

        def runner(argv):
            calls.append(argv)
            return CommandResult(
                0, EMPTY_FIREWALL, ""
            )

        snapshot = IptablesBackend(
            runner=runner
        ).inspect()

        self.assertFalse(snapshot.chain_exists)
        self.assertEqual(calls, [
            (*PREFIX, "-S"),
        ])

    def test_inspection_failure(self):
        def runner(argv):
            return CommandResult(
                4, "", "Permission denied"
            )

        with self.assertRaises(FirewallError):
            IptablesBackend(runner).inspect()

    def test_runner_rejects_mutation(self):
        with self.assertRaises(FirewallError):
            read_only_runner((
                *PREFIX, "-F",
            ))

    def test_runner_rejects_shell(self):
        with self.assertRaises(FirewallError):
            read_only_runner((
                "/bin/sh", "-c", "true",
            ))

    def test_invalid_rule_syntax(self):
        with self.assertRaises(FirewallError):
            owned_rule(
                '-A LDB_OUTPUT --comment "invalid'
            )

    def test_nftables_config_rejected(self):
        data = parse_config({
            "schema_version": 1,
            "backend": "nftables",
            "redirects": [],
        })

        with self.assertRaises(FirewallError):
            IptablesBackend().plan(
                data,
                parse_snapshot(EMPTY_FIREWALL),
            )


if __name__ == "__main__":
    unittest.main()
