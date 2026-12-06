"""Read-only CLI foundation."""

import argparse
from dataclasses import asdict
import json
import sys

from . import __version__
from .config import ConfigError, load_config
from .firewall import FirewallError, IptablesBackend


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="linux-dnat-bridge",
        description="Persistent network redirects for Linux",
    )

    parser.add_argument(
        "--version", action="version", version=__version__
    )

    parser.add_argument(
        "--config",
        default="/etc/linux-dnat-bridge/config.toml",
    )

    commands = parser.add_subparsers(
        dest="command", required=True
    )

    commands.add_parser(
        "validate", help="Validate configuration"
    )

    commands.add_parser(
        "plan", help="Display intended redirects without applying"
    )

    commands.add_parser(
        "inspect",
        help="Inspect existing iptables rules",
    )

    commands.add_parser(
        "firewall-plan",
        help="Generate a non-executable firewall rule plan",
    )

    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    if args.command in ("inspect", "firewall-plan"):
        if config.backend not in ("auto", "iptables"):
            print(
                "Backend not yet implemented",
                file=sys.stderr,
            )
            return 2

        try:
            backend = IptablesBackend()
            snapshot = backend.inspect()

            result = (
                snapshot
                if args.command == "inspect"
                else backend.plan(config, snapshot)
            )

            print(json.dumps(asdict(result), indent=2))
            return 0

        except FirewallError as exc:
            print(
                f"Firewall error: {exc}",
                file=sys.stderr,
            )
            return 3

    if args.command == "validate":
        print(
            f"Valid configuration: "
            f"{len(config.redirects)} redirects"
        )
        return 0

    result = {
        "schema_version": config.schema_version,
        "backend": config.backend,
        "scope": "host-local-output",
        "dry_run": True,
        "redirects": [
            asdict(rule)
            for rule in config.redirects
            if rule.enabled
        ],
    }

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
