# Firewall engine

## Development stage

The iptables backend supports read-only inspection,
rule generation, ownership annotations and structural
drift detection.

Generated plans are not executable transactions.

## Scope

- IPv4 destination NAT
- Host-local OUTPUT traffic
- Explicit TCP and UDP port matching
- Dedicated LDB_OUTPUT chain
- No forwarding or inbound port exposure

## Rule ownership

Rules are annotated with linux-dnat-bridge comments.

Comments identify intended ownership but are not a
security boundary or proof of ownership.

An existing chain is never modified by this implementation.

## Safety

The subprocess runner accepts exactly one read-only
iptables command.

The planning engine cannot apply, delete or flush rules.

External conflict analysis, semantic normalization,
transaction locking, rollback and runtime validation
are required before enabling mutation.

## Usage

Inspect firewall state:

    sudo linux-dnat-bridge --config config.toml inspect

Generate an illustrative rule plan:

    sudo linux-dnat-bridge --config config.toml firewall-plan

These operations do not modify firewall rules.

The current implementation does not guarantee that a
generated plan is safe to execute manually.
