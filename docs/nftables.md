# Native nftables backend

The native backend supports read-only JSON inspection
and non-executable rule planning.

## Scope

- IPv4 host-local OUTPUT destination NAT
- Explicit TCP and UDP port selectors
- Reserved table: ip linux_dnat_bridge
- Reserved chain: output
- NAT priority: -100

## Backend selection

The auto mode prefers iptables when available.
Native nftables is selected when explicitly configured
or when iptables is unavailable.

This is executable availability detection, not a full
assessment of the active firewall architecture.

The project never activates both backends together.

## Safety

The native backend refuses to generate creation
commands when the reserved table already exists
or an external IPv4/inet OUTPUT base chain is found.

Ownership comments are annotations, not proof.

Full semantic conflict detection, drift reconciliation,
kernel syntax verification, atomic transactions,
locking and rollback remain future work.

No generated plan is safe for automatic execution
at this development stage.

## Inspection

    sudo linux-dnat-bridge \
      --config examples/nftables.toml inspect

## Planning

    sudo linux-dnat-bridge \
      --config examples/nftables.toml firewall-plan
