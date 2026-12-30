# Linux DNAT Bridge

**Preserve connectivity. Detect failures. Restore confidence.**

Local-first Linux destination NAT planning,
connectivity diagnostics and infrastructure intelligence.

Keep track of legacy endpoint connectivity when
devices move between private networks.

[![Open in HACS / Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=ChristophKomenda&repository=linux-dnat-bridge&category=integration)

**Linux DNAT Bridge** is included in the [HACS default catalog](https://github.com/hacs/default/pull/16172). The native integration requires a running Linux host diagnostics API over trusted HTTPS and a read-only token. HACS does not install the host service or modify firewall rules.

[Host quick start](#quick-start) · [Home Assistant setup](#home-assistant)

[Releases](https://github.com/ChristophKomenda/linux-dnat-bridge/releases)
· [Home Assistant](docs/home-assistant.md)
· [Dashboard](docs/dashboard.md)
· [Security](SECURITY.md)

[![CI](https://github.com/ChristophKomenda/linux-dnat-bridge/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ChristophKomenda/linux-dnat-bridge/actions/workflows/ci.yml)
[![HACS & Hassfest](https://github.com/ChristophKomenda/linux-dnat-bridge/actions/workflows/hacs-validation.yml/badge.svg?branch=main)](https://github.com/ChristophKomenda/linux-dnat-bridge/actions/workflows/hacs-validation.yml)

## Stay connected. Stay aware. Stay prepared.

- **Preserve connectivity:** plan host-local IPv4
  redirects for private network environments.
- **Detect failures:** compare direct and redirected
  TCP endpoint observations.
- **Understand instability:** inspect historical
  observations, flapping and observed outages.
- **Restore confidence:** follow connectivity recovery
  through native Home Assistant entities and dashboards.

## One project. Two complementary workflows.

### Standalone Linux tooling

- Versioned TOML configuration.
- Strict RFC1918 IPv4 redirect validation.
- Read-only iptables and nftables inspection.
- Illustrative firewall planning.
- TCP connectivity diagnostics.
- SQLite observation history.
- Prometheus exposition text.
- Experimental native nftables transactions.

Python 3.11+ on Linux.

No mandatory runtime Python dependencies.
No Home Assistant or MQTT broker required.

### Home Assistant connectivity intelligence

- Native custom integration.
- Secure read-only HTTPS diagnostics API.
- UI configuration.
- Multiple monitored hosts.
- Dynamic entity discovery.
- Stable host and redirect identities.
- Configurable polling.
- Native connectivity dashboard.
- English and German interface.
- Explicit stale and unavailable states.
- Failure-first diagnostic presentation.

No cloud account required.

## Architecture

    Linux host
      |
      +-- Configuration and firewall inspection
      +-- Connectivity diagnostics
      +-- SQLite observation history
      +-- Atomic diagnostic snapshots
      |
      +-- Read-only HTTPS API
              |
              +-- Home Assistant integration
                      |
                      +-- Native entities
                      +-- Connectivity dashboard
                      +-- User-defined automations

Home Assistant never modifies firewall rules.

## Quick start

Download the wheel from the GitHub release
and install it into a dedicated virtual environment.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install ./linux_dnat_bridge-0.5.2-py3-none-any.whl
.venv/bin/linux-dnat-bridge --version
```

Copy examples/config.toml from the repository
and adjust addresses and ports to your environment.

```sh
.venv/bin/linux-dnat-bridge --config config.toml validate
.venv/bin/linux-dnat-bridge --config config.toml plan
.venv/bin/python -m linux_dnat_bridge.diagnostics --config config.toml
```

## Home Assistant

Monitor Linux DNAT Bridge directly from Home Assistant.

**Minimum Home Assistant version: 2026.11.0.**

### Installation

1. Open HACS (Marketplace in Home Assistant 2026.11 and newer).
2. Search for **Linux DNAT Bridge** and open the integration.
   If it is not listed, open the three-dot menu in HACS,
   select **Custom repositories**, add
   `https://github.com/ChristophKomenda/linux-dnat-bridge`
   with category **Integration**, and search again.
3. Select **Download**, confirm the latest stable release,
   and wait for the download to finish.
4. Restart Home Assistant.
5. Go to **Settings → Devices & services → Add integration**
   and select **Linux DNAT Bridge**.
6. Enter the **HTTPS server URL** and read-only **API token**,
   then submit the configuration.

A running Linux DNAT Bridge HTTPS diagnostics API,
trusted certificate, persistent host identity and
read-only API token are required.

The custom integration does not install the Linux host
service or modify firewall rules.

See the [integration documentation](docs/home-assistant.md)
and [dashboard setup guide](docs/dashboard.md).

## Quality and validation

| Validation area | Checks |
|---|---:|
| Linux core regression | 155 |
| Home Assistant client contract | 20 |
| Frontend contract | 18 |
| Extended cross-version runtime | 58 |
| Total | 251 |

The total includes repeated test executions across
different environments and is not a unique test count.

### Verified Home Assistant behavior

- Independent multi-host identities.
- Dynamic discovery from 46 to 70 entities.
- API outage isolation and automatic recovery.
- Restart persistence.
- Duplicate host rejection.
- Host identity protection.
- Reconfiguration and reload.
- Entity and device registry cleanup.
- Automatic reauthentication after token rotation.
- Dashboard static resource integrity.

Extended runtime validation passed on Home Assistant
Container 2026.11.1 and 2026.12.0 on ARM64.

SQLite connection lifecycle regression testing passed
without the previously observed ResourceWarnings.

### Validation evidence

- [Extended runtime evidence](docs/validation/extended-runtime-reliability.md)
- [HA 2026.11.1 results](docs/validation/extended-runtime-2026.11.1.json)
- [HA 2026.12.0 results](docs/validation/extended-runtime-2026.12.0.json)
- [Reproducible runtime runner](tests_runtime/extended/README.md)
- [Initial HA runtime](docs/validation/home-assistant-runtime.md)
- [Browser validation](docs/validation/dashboard-browser.json)
- [Dashboard resource validation](docs/validation/dashboard-ha-runtime.json)

## Security and safety

Local-first and read-only monitoring by design.

- Verified HTTPS for Home Assistant API access.
- Bearer authentication.
- Stable host identity checks.
- Bounded API responses and connection limits.
- No API credentials in dashboard JavaScript.
- No remote firewall mutation through the diagnostics API.

Experimental native nftables mutation must be
explicitly enabled. It is not recommended for
production firewall migration.

The experimental runtime is not a general-purpose
firewall manager and does not provide complete
external firewall coordination or persistent rollback
history.

Existing connections may retain conntrack state.

TCP reachability does not establish device identity,
application health or NAT rule ownership.

Sample success rate is not continuous uptime.
UDP diagnostics are unsupported.

## Release status

v0.5.2 is the stable Connectivity Intelligence
and Home Assistant Edition.

The stable scope covers configuration validation,
read-only inspection, connectivity diagnostics,
historical intelligence and the native monitoring
integration.

The following remain outside the validated scope:

- Home Assistant OS runtime.
- Integrated Lovelace browser rendering.
- Live SQLite history through the HTTPS API.
- Production service deployment.

Experimental firewall mutation remains experimental
and is not recommended for production migration.

MQTT and Infrastructure NOC integration are
planned for future development.

## Documentation

- [Firewall architecture](docs/firewall-engine.md)
- [Native nftables backend](docs/nftables.md)
- [Connectivity diagnostics](docs/connectivity.md)
- [Runtime limitations](docs/runtime.md)
- [Home Assistant](docs/home-assistant.md)
- [Dashboard](docs/dashboard.md)
- [Changelog](CHANGELOG.md)
- [Security policy](SECURITY.md)

## License

MIT.
