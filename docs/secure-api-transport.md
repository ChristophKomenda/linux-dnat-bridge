# Secure Diagnostics API Transport

Development scope for Linux DNAT Bridge v0.5.0.

## Local defaults

The API listens on 127.0.0.1:9110 by default.
Loopback HTTP remains available for local development.

## Remote transport

Remote access requires all of:

- An explicit IPv4 bind address.
- The --allow-remote flag.
- A TLS certificate.
- The corresponding private key.
- Bearer authentication.

Wildcard binding is rejected.

Example:

    python -m linux_dnat_bridge.api \
      --snapshot /var/lib/linux-dnat-bridge/diagnostics.json \
      --host-id YOUR_PERSISTENT_UUID \
      --bind 192.168.10.20 \
      --port 9110 \
      --allow-remote \
      --tls-cert /etc/linux-dnat-bridge/tls/cert.pem \
      --tls-key /etc/linux-dnat-bridge/tls/key.pem

The certificate must contain a subject alternative name
matching the address or hostname used by clients.

Clients must verify the server certificate.
Do not disable certificate verification.

Use a trusted internal CA or another appropriately
managed certificate trust chain.

## Authentication

Set DNAT_BRIDGE_API_TOKEN in the service environment.

Generate a high-entropy token using a trusted local
secret generator. Do not commit credentials to Git.

The API token authorizes read-only diagnostic access.
It is not a firewall administration credential.

## Resource limits

- Default maximum concurrent connections: 8.
- Default socket timeout: 5 seconds.
- TLS minimum version: 1.2.
- Bounded snapshot size.
- Bounded history result count.

Excess connections are closed without processing.

Socket timeouts are inactivity limits, not absolute
request deadlines. Slow clients can still occupy slots.
This service is intended for trusted management networks.

Do not expose the API directly to the public internet.

## Systemd deployment template

The supplied service is an example, not an installer.

Its default configuration is loopback-only.

Operators must provision the unprivileged service account,
virtual environment, persistent host UUID, protected
environment file and readable diagnostic files separately.

Keep the environment file root-owned with mode 0600.
Use a dedicated service identity and appropriate permissions
for snapshots, SQLite files and TLS private keys.

The API requires no Linux network administration capability.

The existing firewall runtime and collector remain separate.

Remote deployment requires a deliberate service override
and network access restricted to trusted monitoring clients.

## Lifecycle

SIGINT and SIGTERM stop the listener.
Worker threads are daemon threads and may be interrupted
when the process exits.

No firewall reconciliation or firewall rollback is performed
by the diagnostics service.

## Remaining validation

The service template has not yet been validated through
a complete production systemd installation.

Native Home Assistant client trust, reconnect behavior,
remote multi-host deployment and full service lifecycle
tests remain separate release requirements.
