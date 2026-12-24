# Home Assistant Integration

Native custom integration for Linux DNAT Bridge.

Status: v0.5.0 stable monitoring integration.

## Architecture

Linux DNAT Bridge collector and read-only HTTPS API run
on the monitored Linux host.

Home Assistant connects remotely to the API.

The integration does not install or manage firewall rules.

## Requirements

- Home Assistant 2026.11.0 or newer.
- Linux DNAT Bridge diagnostics API v1.
- Connectivity Intelligence capability.
- HTTPS with a certificate trusted by Home Assistant.
- Read-only API bearer token.
- A persistent host UUID.

No MQTT broker is required.

## Installation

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

The certificate must be trusted by Home Assistant.

The monitored Linux host must already run the
compatible diagnostics API.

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

## Validated compatibility

Home Assistant Container:

- 2026.11.1 on ARM64: 29/29 extended runtime checks.
- 2026.12.0 on ARM64: 29/29 extended runtime checks.

Validated behavior includes multi-host discovery,
outage recovery, restart persistence, reconfiguration,
registry cleanup and automatic reauthentication.

See the extended runtime reliability evidence in
docs/validation/extended-runtime-reliability.md.

## Validation limitations

Home Assistant OS, integrated Lovelace browser rendering
and live SQLite history through the HTTPS API remain
separate validation scopes.

Synthetic connectivity observations do not establish
production firewall correctness.

Certificate trust must be configured appropriately
for each deployment. Verification must remain enabled.

The integration never performs firewall mutations.
