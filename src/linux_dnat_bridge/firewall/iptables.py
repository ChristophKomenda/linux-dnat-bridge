"""Host-local iptables DNAT planning and inspection."""

import shlex

from ..config import Config, Redirect
from .base import (
    FirewallBackend,
    FirewallError,
    FirewallPlan,
    FirewallSnapshot,
    Runner,
)
from .runner import read_only_runner


CHAIN = "LDB_OUTPUT"
OWNER_PREFIX = "linux-dnat-bridge:"
HOOK_COMMENT = OWNER_PREFIX + "output-hook"

PREFIX = (
    "iptables", "-w", "10",
    "-t", "nat",
)


def rule_arguments(rule: Redirect) -> tuple[str, ...]:
    return (
        "-d", f"{rule.source}/32",
        "-p", rule.protocol,
        "-m", rule.protocol,
        "--dport", str(rule.port),
        "-m", "comment",
        "--comment", OWNER_PREFIX + rule.name,
        "-j", "DNAT",
        "--to-destination", rule.destination,
    )


def parse_rule(line: str) -> tuple[str, ...]:
    try:
        return tuple(shlex.split(line))
    except ValueError as exc:
        raise FirewallError(
            "Unable to parse firewall rule"
        ) from exc


def option_value(
    tokens: tuple[str, ...],
    option: str,
) -> str | None:
    try:
        position = tokens.index(option)
        return tokens[position + 1]
    except (ValueError, IndexError):
        return None


def owned_rule(line: str) -> bool:
    tokens = parse_rule(line)
    comment = option_value(tokens, "--comment")
    return bool(
        comment
        and comment.startswith(OWNER_PREFIX)
    )


def canonical_rule(line: str) -> tuple[str, ...]:
    return parse_rule(line)


def parse_snapshot(text: str) -> FirewallSnapshot:
    lines = tuple(
        line.strip()
        for line in text.splitlines()
        if line.strip()
    )

    output_rules = tuple(
        line for line in lines
        if line.startswith("-A OUTPUT ")
    )

    managed_rules = tuple(
        line for line in lines
        if line.startswith(f"-A {CHAIN} ")
    )

    references = []

    for line in lines:
        if not line.startswith("-A "):
            continue

        tokens = parse_rule(line)

        if (
            option_value(tokens, "-j") == CHAIN
            or option_value(tokens, "-g") == CHAIN
        ):
            references.append(line)

    return FirewallSnapshot(
        backend="iptables",
        chain_exists=f"-N {CHAIN}" in lines,
        output_rules=output_rules,
        managed_rules=managed_rules,
        managed_chain_references=tuple(references),
    )


def expected_rules(
    config: Config,
) -> tuple[tuple[str, ...], ...]:
    return tuple(
        ("-A", CHAIN, *rule_arguments(rule))
        for rule in config.redirects
        if rule.enabled
    )


def expected_hook() -> tuple[str, ...]:
    return (
        "-A", "OUTPUT",
        "-m", "comment",
        "--comment", HOOK_COMMENT,
        "-j", CHAIN,
    )


def detect_drift(
    config: Config,
    snapshot: FirewallSnapshot,
) -> tuple[str, ...]:
    warnings = []

    if not snapshot.chain_exists:
        warnings.append("Managed chain is missing")

    actual = tuple(
        canonical_rule(line)
        for line in snapshot.managed_rules
    )

    if actual != expected_rules(config):
        warnings.append(
            "Managed rules differ from configuration"
        )

    hooks = tuple(
        canonical_rule(line)
        for line in snapshot.managed_chain_references
    )

    if hooks != (expected_hook(),):
        warnings.append(
            "Managed OUTPUT hook is missing or differs"
        )

    return tuple(warnings)


class IptablesBackend(FirewallBackend):

    def __init__(
        self,
        runner: Runner = read_only_runner,
    ) -> None:
        self.runner = runner

    def inspect(self) -> FirewallSnapshot:
        result = self.runner(
            (*PREFIX, "-S")
        )

        if result.returncode != 0:
            raise FirewallError(
                result.stderr.strip()
                or "iptables inspection failed"
            )

        return parse_snapshot(result.stdout)

    def plan(
        self,
        config: Config,
        snapshot: FirewallSnapshot,
    ) -> FirewallPlan:
        if config.backend not in ("auto", "iptables"):
            raise FirewallError(
                "Configuration requires a different backend"
            )

        if snapshot.backend != "iptables":
            raise FirewallError(
                "Snapshot belongs to a different backend"
            )

        commands = []
        warnings = list(
            detect_drift(config, snapshot)
        )

        if snapshot.chain_exists:
            if not snapshot.managed_rules:
                warnings.append(
                    "Existing empty chain ownership is unverified"
                )

            if any(
                not owned_rule(line)
                for line in snapshot.managed_rules
            ):
                warnings.append(
                    "Unmanaged rules found in reserved chain"
                )

            if any(
                canonical_rule(line) != expected_hook()
                for line in snapshot.managed_chain_references
            ):
                warnings.append(
                    "Unexpected reference to reserved chain"
                )

            warnings.append(
                "Existing-chain reconciliation requires "
                "transaction and ownership validation"
            )

        else:
            if snapshot.managed_chain_references:
                warnings.append(
                    "Inconsistent chain reference detected"
                )
            else:
                commands.append(
                    (*PREFIX, "-N", CHAIN)
                )

                for rule in config.redirects:
                    if rule.enabled:
                        commands.append(
                            (
                                *PREFIX,
                                "-A", CHAIN,
                                *rule_arguments(rule),
                            )
                        )

                commands.append(
                    (*PREFIX, *expected_hook())
                )

        warnings.append(
            "External firewall conflicts and ownership "
            "have not been fully validated"
        )

        return FirewallPlan(
            backend="iptables",
            scope="host-local-output",
            commands=tuple(commands),
            warnings=tuple(warnings),
            executable=False,
        )
