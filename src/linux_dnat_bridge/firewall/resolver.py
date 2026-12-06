"""Conservative firewall backend selection."""

import shutil

from .base import FirewallError
from .iptables import IptablesBackend
from .nftables import NftablesBackend


def resolve_backend(
    requested: str,
    which=None,
):
    if which is None:
        which = shutil.which

    if requested == "iptables":

        if not which("iptables"):
            raise FirewallError(
                "Requested iptables backend is unavailable"
            )

        return IptablesBackend()

    if requested == "nftables":

        if not which("nft"):
            raise FirewallError(
                "Requested nftables backend is unavailable"
            )

        return NftablesBackend()

    if requested != "auto":
        raise FirewallError(
            "Unknown firewall backend"
        )

    # Prefer the existing compatibility interface.
    # This avoids selecting both native nftables and
    # iptables-nft for the same host.

    if which("iptables"):
        return IptablesBackend()

    if which("nft"):
        return NftablesBackend()

    raise FirewallError(
        "No supported firewall backend installed"
    )
