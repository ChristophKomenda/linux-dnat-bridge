"""Firewall abstraction and safe planning."""

from .base import FirewallError
from .iptables import IptablesBackend
from .nftables import NftablesBackend
from .resolver import resolve_backend

__all__ = [
    "FirewallError",
    "IptablesBackend",
    "NftablesBackend",
    "resolve_backend",
]
