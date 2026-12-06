"""Strict, versioned configuration for host-local redirects."""

from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
import re
import tomllib


class ConfigError(ValueError):
    """Invalid or unsupported configuration."""


PRIVATE_NETWORKS = tuple(
    IPv4Network(network)
    for network in (
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
    )
)


@dataclass(frozen=True)
class Redirect:
    name: str
    source: str
    destination: str
    protocol: str
    port: int
    enabled: bool = True


@dataclass(frozen=True)
class Config:
    schema_version: int
    backend: str
    redirects: tuple[Redirect, ...]


def validate_address(value: object) -> str:
    if not isinstance(value, str):
        raise ConfigError("Address must be a string")

    try:
        address = IPv4Address(value)
    except ValueError as exc:
        raise ConfigError(f"Invalid IPv4 address: {value}") from exc

    if not any(address in network for network in PRIVATE_NETWORKS):
        raise ConfigError("Only RFC1918 IPv4 addresses are supported")

    return str(address)


def reject_unknown(data: dict, allowed: set[str]) -> None:
    unknown = set(data) - allowed
    if unknown:
        raise ConfigError(
            f"Unknown configuration fields: {sorted(unknown)}"
        )


def parse_config(data: dict) -> Config:
    if not isinstance(data, dict):
        raise ConfigError("Expected configuration table")

    reject_unknown(
        data,
        {"schema_version", "backend", "redirects"},
    )

    version = data.get("schema_version")
    if type(version) is not int or version != 1:
        raise ConfigError("Unsupported schema version")

    backend = data.get("backend", "auto")
    if backend not in ("auto", "iptables", "nftables"):
        raise ConfigError("Unsupported firewall backend")

    entries = data.get("redirects", [])
    if not isinstance(entries, list):
        raise ConfigError("Redirects must be an array")

    if len(entries) > 256:
        raise ConfigError("Maximum of 256 redirects supported")

    redirects = []
    names = set()
    matches = set()

    for item in entries:
        if not isinstance(item, dict):
            raise ConfigError("Invalid redirect table")

        reject_unknown(
            item,
            {
                "name", "source", "destination",
                "protocol", "port", "enabled",
            },
        )

        name = item.get("name")
        if not isinstance(name, str) or not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", name
        ):
            raise ConfigError("Invalid redirect name")

        if name in names:
            raise ConfigError(f"Duplicate redirect name: {name}")

        source = validate_address(item.get("source"))
        destination = validate_address(item.get("destination"))

        if source == destination:
            raise ConfigError("Self redirects are not allowed")

        protocol = item.get("protocol", "tcp")
        if protocol not in ("tcp", "udp"):
            raise ConfigError("Unsupported protocol")

        port = item.get("port")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ConfigError("Port must be between 1 and 65535")

        enabled = item.get("enabled", True)
        if type(enabled) is not bool:
            raise ConfigError("Enabled must be a boolean")

        match = (source, protocol, port)

        if enabled and match in matches:
            raise ConfigError(f"Conflicting redirect: {name}")

        if enabled:
            matches.add(match)

        names.add(name)

        redirects.append(
            Redirect(
                name=name,
                source=source,
                destination=destination,
                protocol=protocol,
                port=port,
                enabled=enabled,
            )
        )

    active_sources = {
        (r.source, r.protocol, r.port)
        for r in redirects if r.enabled
    }

    for redirect in redirects:
        target = (
            redirect.destination,
            redirect.protocol,
            redirect.port,
        )
        if redirect.enabled and target in active_sources:
            raise ConfigError("Chained redirects are not supported")

    return Config(version, backend, tuple(redirects))


def load_config(path: str | Path) -> Config:
    try:
        with Path(path).open("rb") as handle:
            return parse_config(tomllib.load(handle))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(str(exc)) from exc
