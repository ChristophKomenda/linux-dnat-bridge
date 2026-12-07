# Home Assistant Integration

Native custom integration for Linux DNAT Bridge.

Status: v0.5.0-rc.1 release candidate.

## Architecture

Linux DNAT Bridge collector and read-only HTTPS API run
on the monitored Linux host.

Home Assistant connects remotely to the API.

The integration does not install or manage firewall rules.

## Requirements

- Home Assistant 2026.11 or newer (target compatibility).
- Linux DNAT Bridge diagnostics API v1.
- Connectivity Intelligence capability.
- HTTPS with a certificate trusted by Home Assistant.
- Read-only API bearer token.
- A persistent host UUID.

No MQTT broker is required.

## Installation preview

The repository contains a HACS-compatible custom component
layout. Home Assistant Container runtime validation has passed.
Full HACS installation validation remains pending.

Do not install this development version on production systems.

## Integration features

- UI configuration.
- Multiple monitored hosts.
- Stable host and redirect identities.
- Config entry reauthentication and reconfiguration.
- Configurable polling interval.
- Shared asynchronous HTTP client.
- Native sensor and binary sensor platforms.
- Dynamic discovery of new redirect names.
- Privacy-conscious diagnostics export.
- English and German configuration dialogs.

## Security

HTTPS certificate verification is mandatory.

The integration does not follow HTTP redirects.
Only explicitly supported read-only endpoints are used.

Do not disable certificate validation.

The API token is stored in the Home Assistant config entry.
Protect Home Assistant backups and configuration storage.

## Data quality

A stale snapshot is not treated as fresh connectivity data.

Historical intelligence is combined with diagnostics only
when their observation timestamps match.

TCP connectivity does not establish NAT ownership,
application health or device identity.

Sample success rate is not continuous uptime.

## Development limitations

The current client contract tests do not replace full
Home Assistant config-flow, coordinator and entity tests.

HAOS and Home Assistant Container runtime validation,
certificate trust deployment, entity translations,
device cleanup and HACS installation validation remain
required before a stable release.
