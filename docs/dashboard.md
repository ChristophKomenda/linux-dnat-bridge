# Connectivity Intelligence Dashboard

Native Home Assistant custom card for Linux DNAT Bridge.

## Design

Stay aware. Detect early. Recover confidently.

- Automatic host and redirect discovery.
- Multiple monitored hosts.
- Responsive layout.
- Native Home Assistant theme variables.
- English and German interface.
- Failure-first ordering.
- Expandable diagnostic details.
- Explicit stale and unavailable states.
- Keyboard-operable controls.

## Setup

Install and configure the Linux DNAT Bridge integration.

The integration registers the following static resource:

    /linux_dnat_bridge/frontend/linux-dnat-bridge-card.js

In Home Assistant, register this URL as a dashboard
resource of type JavaScript module.

Example card configuration:

    type: custom:linux-dnat-bridge-card
    title: Connectivity Intelligence

An optional host_id restricts the card to one configured
host UUID.

Without host_id, the card discovers available hosts
and offers a host selector when multiple hosts exist.

## Architecture

The dashboard uses native Home Assistant entity states.

Non-secret discovery attributes identify host UUID,
redirect identity and measurement type.

No additional diagnostics WebSocket API is required.
No direct access to the Linux API from the browser.
No credentials are included in the JavaScript resource.
No external JavaScript dependencies.

The card cannot modify firewall configuration.

## Interpretation

Unknown and unavailable observations are not presented
as healthy or zero-valued measurements.

Sample success rate is not continuous uptime.

TCP reachability does not establish NAT rule ownership,
device identity or application health.

## Validation

Frontend contract tests:

    node --test tests_frontend/dashboard.test.mjs

The tests verify state classification, discovery,
multi-host grouping and missing-data behavior.

Actual browser rendering, resource loading, responsive
layout and Home Assistant runtime registration remain
separate validation requirements.
