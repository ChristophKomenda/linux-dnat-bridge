"""Read-only native nftables inspection and planning."""

import json
import shutil
import subprocess

from ..config import Config, Redirect
from .base import (
    CommandResult,
    FirewallBackend,
    FirewallError,
    FirewallPlan,
    FirewallSnapshot,
    Runner,
)


TABLE = "linux_dnat_bridge"
CHAIN = "output"
FAMILY = "ip"
OWNER = "linux-dnat-bridge"
INSPECT_COMMAND = ("nft", "-j", "list", "ruleset")


def nft_runner(
    argv: tuple[str, ...],
) -> CommandResult:

    if argv != INSPECT_COMMAND:
        raise FirewallError(
            "Only read-only nftables inspection is allowed"
        )

    executable = shutil.which("nft")

    if executable is None:
        raise FirewallError(
            "nft executable not found"
        )

    try:
        result = subprocess.run(
            (executable, *argv[1:]),
            capture_output=True,
            text=True,
            timeout=15,
            shell=False,
            check=False,
        )

    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FirewallError(
            f"nftables inspection failed: {exc}"
        ) from exc

    return CommandResult(
        result.returncode,
        result.stdout,
        result.stderr,
    )


def canonical(value: dict) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
    )


def managed_object(value: dict) -> bool:
    return (
        value.get("family") == FAMILY
        and value.get("table") == TABLE
    )


def parse_snapshot(text: str) -> FirewallSnapshot:

    try:
        document = json.loads(text)
    except (ValueError, TypeError) as exc:
        raise FirewallError(
            "Invalid nftables JSON"
        ) from exc

    if not isinstance(document, dict):
        raise FirewallError(
            "Invalid nftables document"
        )

    entries = document.get("nftables")

    if not isinstance(entries, list):
        raise FirewallError(
            "Missing nftables object list"
        )

    table_exists = False
    managed = []
    output = []
    references = []

    for entry in entries:

        if not isinstance(entry, dict) or len(entry) != 1:
            raise FirewallError(
                "Invalid nftables object"
            )

        kind, value = next(iter(entry.items()))

        if not isinstance(value, dict):
            raise FirewallError(
                "Invalid nftables object payload"
            )

        if kind == "table":
            if (
                value.get("family") == FAMILY
                and value.get("name") == TABLE
            ):
                table_exists = True
                managed.append(canonical(entry))

        elif managed_object(value):
            managed.append(canonical(entry))

        if (
            kind == "chain"
            and value.get("hook") == "output"
            and value.get("family") in ("ip", "inet")
            and not managed_object(value)
        ):
            output.append(canonical(entry))

        if (
            kind == "chain"
            and managed_object(value)
            and value.get("hook") == "output"
        ):
            references.append(canonical(entry))

    if managed and not table_exists:
        raise FirewallError(
            "Managed objects exist without managed table"
        )

    return FirewallSnapshot(
        backend="nftables",
        chain_exists=table_exists,
        output_rules=tuple(output),
        managed_rules=tuple(managed),
        managed_chain_references=tuple(references),
    )


def rule_arguments(rule: Redirect) -> tuple[str, ...]:

    return (
        "nft",
        "add", "rule",
        FAMILY, TABLE, CHAIN,
        "ip", "daddr", rule.source,
        rule.protocol, "dport", str(rule.port),
        "dnat", "to", rule.destination,
        "comment", f'"{OWNER}:{rule.name}"',
    )


def expected_commands(
    config: Config,
) -> tuple[tuple[str, ...], ...]:

    commands = [
        (
            "nft", "create", "table",
            FAMILY, TABLE,
        ),
        (
            "nft", "add", "chain",
            FAMILY, TABLE, CHAIN,
            "{",
            "type", "nat", ";",
            "hook", "output",
            "priority", "-100", ";",
            "policy", "accept", ";",
            "}",
        ),
    ]

    commands.extend(
        rule_arguments(rule)
        for rule in config.redirects
        if rule.enabled
    )

    return tuple(commands)


def ownership_warnings(
    snapshot: FirewallSnapshot,
) -> tuple[str, ...]:

    warnings = []

    for raw in snapshot.managed_rules:
        entry = json.loads(raw)
        kind, value = next(iter(entry.items()))

        if kind == "rule":
            comment = value.get("comment")

            if (
                not isinstance(comment, str)
                or not comment.startswith(OWNER + ":")
            ):
                warnings.append(
                    "Unmanaged rule in reserved table"
                )

            if value.get("chain") != CHAIN:
                warnings.append(
                    "Rule exists in unexpected managed chain"
                )

        elif kind == "chain":
            if (
                value.get("name") != CHAIN
                or value.get("type") != "nat"
                or value.get("hook") != "output"
                or value.get("prio") != -100
                or value.get("policy") != "accept"
            ):
                warnings.append(
                    "Unexpected managed chain configuration"
                )

        elif kind == "table":
            continue

        else:
            warnings.append(
                "Unexpected object in reserved table"
            )

    return tuple(dict.fromkeys(warnings))


class NftablesBackend(FirewallBackend):

    def __init__(
        self,
        runner: Runner = nft_runner,
    ) -> None:
        self.runner = runner

    def inspect(self) -> FirewallSnapshot:

        result = self.runner(INSPECT_COMMAND)

        if result.returncode != 0:
            raise FirewallError(
                result.stderr.strip()
                or "nftables inspection failed"
            )

        return parse_snapshot(result.stdout)

    def plan(
        self,
        config: Config,
        snapshot: FirewallSnapshot,
    ) -> FirewallPlan:

        if config.backend not in ("auto", "nftables"):
            raise FirewallError(
                "Configuration requires a different backend"
            )

        if snapshot.backend != "nftables":
            raise FirewallError(
                "Snapshot belongs to a different backend"
            )

        warnings = list(ownership_warnings(snapshot))
        commands = ()

        if snapshot.chain_exists:
            warnings.append(
                "Existing table requires ownership, "
                "semantic drift and transaction validation"
            )

        elif snapshot.output_rules:
            warnings.append(
                "External IPv4 or inet OUTPUT base chains "
                "exist; conflict analysis is required"
            )

        else:
            commands = expected_commands(config)

        warnings.append(
            "Native nftables plans are illustrative only; "
            "atomic execution is not implemented"
        )

        return FirewallPlan(
            backend="nftables",
            scope="host-local-output",
            commands=commands,
            warnings=tuple(warnings),
            executable=False,
        )
