"""Firewall backend contracts."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol

from ..config import Config


class FirewallError(RuntimeError):
    """Firewall inspection or planning error."""


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class Runner(Protocol):

    def __call__(
        self, argv: tuple[str, ...]
    ) -> CommandResult:
        ...


@dataclass(frozen=True)
class FirewallSnapshot:
    backend: str
    chain_exists: bool
    output_rules: tuple[str, ...]
    managed_rules: tuple[str, ...]
    managed_chain_references: tuple[str, ...] = ()


@dataclass(frozen=True)
class FirewallPlan:
    backend: str
    scope: str
    commands: tuple[tuple[str, ...], ...]
    warnings: tuple[str, ...]
    executable: bool = False


class FirewallBackend(ABC):

    @abstractmethod
    def inspect(self) -> FirewallSnapshot:
        """Read current firewall state."""

    @abstractmethod
    def plan(
        self,
        config: Config,
        snapshot: FirewallSnapshot,
    ) -> FirewallPlan:
        """Generate a non-executing firewall plan."""
