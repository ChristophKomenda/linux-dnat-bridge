# Linux DNAT Bridge

**Preserve connectivity. Detect failures. Restore confidence.**

Persistent destination NAT management and connectivity
intelligence for Linux infrastructure.

## Development target

Version 0.4.0

## Project goals

- Persistent host-local network redirects
- Safe and isolated firewall rule management
- Connectivity diagnostics and recovery
- Historical availability analysis
- Prometheus monitoring
- Home Assistant MQTT integration

## Development status

Initial development. Not yet production-ready.

## v0.4.0-rc.1 scope

Read-only iptables and nftables inspection and planning, TCP diagnostics,
SQLite history, Prometheus exposition and experimental native nftables runtime.
See docs/runtime.md for restrictions. No production deployment is performed.
MQTT, iptables mutation, persistent rollback and full security validation remain
outstanding; this is not a stable release.
