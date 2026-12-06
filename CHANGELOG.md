# Changelog

## 0.4.0

First standalone release of the configuration, planning and diagnostics CLI.

- Strict configuration validation and backend selection.
- Read-only iptables/nftables inspection and planning.
- TCP endpoint classification, SQLite observation history and Prometheus text output.
- Experimental native nftables atomic apply/remove and example reconciliation units.
- Packaging and isolated TCP runtime regression gate.

Known limitations: no iptables mutation, persistent rollback history, comprehensive external conflict coordination, verified systemd installation, MQTT or Home Assistant discovery. Experimental runtime is not recommended for production migration.
