# Experimental runtime

Native nftables only, explicit backend and `--execute` required. iptables is
inspection/planning only. Existing foreign IPv4/inet OUTPUT NAT chains block
mutation (including common Docker configurations). Do not use this runtime to
migrate an existing production rule. It atomically replaces its dedicated table;
failed kernel transactions leave the previous rules intact. This is not a
persistent user-facing rollback history. Ownership comments are not authentication.
Concurrent external firewall changes are not serialized by the application lock.
The included systemd units are examples, not installed or validated automatically.
No automatic backend switching. Existing connections may retain conntrack state.

## Stable package scope

The 0.4.0 package includes this runtime as an experimental opt-in feature only.
Stable packaging does not promote the runtime or example systemd units to
production-ready status. MQTT and Home Assistant discovery are not included.
