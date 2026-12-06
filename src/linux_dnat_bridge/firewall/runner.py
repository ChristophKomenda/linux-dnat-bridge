"""Restricted subprocess runner for firewall inspection."""

import shutil
import subprocess

from .base import CommandResult, FirewallError


def read_only_runner(
    argv: tuple[str, ...],
) -> CommandResult:
    if argv != (
        "iptables", "-w", "10",
        "-t", "nat", "-S",
    ):
        raise FirewallError(
            "Command is not an allowed inspection operation"
        )

    executable = shutil.which("iptables")

    if executable is None:
        raise FirewallError("iptables executable not found")

    try:
        result = subprocess.run(
            (executable, *argv[1:]),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FirewallError(
            f"Firewall inspection failed: {exc}"
        ) from exc

    return CommandResult(
        result.returncode,
        result.stdout,
        result.stderr,
    )
