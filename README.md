# Linux DNAT Bridge

**Preserve connectivity. Detect failures. Restore confidence.**

Standalone Linux tooling for host-local IPv4 destination NAT planning and connectivity diagnostics. Keep track of legacy endpoint addresses when devices move between private networks.

## v0.4.0 scope

- Versioned TOML configuration and validation; TCP/UDP port-specific RFC1918 IPv4 redirects.
- Read-only iptables and native nftables inspection and illustrative rule plans.
- One-shot TCP connectivity diagnostics, optional SQLite observations (30-day retention on write), and Prometheus exposition text.
- Experimental, explicitly enabled native nftables apply/remove runtime using atomic kernel batches and a dedicated table. Not a general-purpose firewall manager.
- Example systemd service and timer for experimental reconciliation; installation is manual and not validated as a service lifecycle.

No runtime Python dependencies. Python 3.11+ on Linux. No Home Assistant, MQTT, cloud account or broker required.

## Install and try

Download the wheel from the GitHub release and install in a virtual environment:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install ./linux_dnat_bridge-0.4.0-py3-none-any.whl
.venv/bin/linux-dnat-bridge --version
```

Copy `examples/config.toml` from the repository and adjust addresses and ports to your own environment.

```sh
.venv/bin/linux-dnat-bridge --config config.toml validate
.venv/bin/linux-dnat-bridge --config config.toml plan
.venv/bin/python -m linux_dnat_bridge.diagnostics --config config.toml
```

Firewall inspection requires appropriate privileges. See [firewall design](docs/firewall-engine.md), [nftables](docs/nftables.md), [diagnostics](docs/connectivity.md) and [runtime limitations](docs/runtime.md).

## Safety and limitations

The regular CLI does not change firewall rules. Plans are illustrative, not verified executable transactions. The experimental runtime must be explicitly invoked with `--execute` and an explicit nftables backend, from a trusted root-owned installation. It refuses foreign IPv4/inet OUTPUT NAT chains, including common Docker setups. Do not use it to migrate an existing production rule. It has no persistent rollback history, no complete external firewall coordination and no writing iptables backend. Existing connections may retain conntrack state. Do not treat ownership comments as authentication. No IP forwarding, inbound port publishing or Layer-2 bridging is provided.

TCP reachability does not establish device identity or application health; UDP diagnostics are unsupported. Prometheus output is text, not a hosted exporter. The version number does not imply production readiness of the experimental runtime.

MQTT and Home Assistant integration are outside this release's scope. See [SECURITY.md](SECURITY.md) for reporting and [CHANGELOG.md](CHANGELOG.md) for changes.

MIT license.
