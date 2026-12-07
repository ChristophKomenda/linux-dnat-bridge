# Diagnostics API v1

Development foundation for Linux DNAT Bridge v0.5.0.

The collector and HTTP API have separate responsibilities.
The collector performs configured TCP probes and atomically
publishes a JSON snapshot. The API only reads that snapshot.

## Supported endpoints

All endpoints require an Authorization: Bearer token header.

- GET /api/v1/info
- GET /api/v1/health
- GET /api/v1/redirects
- GET /api/v1/diagnostics

Responses include an API version and a persistent,
operator-provided UUID identifying the monitored host.

Redirect names are stable identifiers within a host.
Renaming redirects changes their identity.

## Health states

- healthy: all monitored TCP endpoint pairs are reachable
- degraded: at least one monitored pair is not fully reachable
- stale: the snapshot exceeds the configured age threshold
- unknown: no supported TCP observations exist

UDP reachability is unsupported.

TCP reachability does not prove that a NAT rule is installed,
that the intended device answered, or that an application
is healthy.

## Security boundary

- Loopback-only listener.
- Bearer authentication using constant-time comparison.
- Minimum token length of 32 characters.
- No firewall management endpoints.
- No command execution.
- No remotely supplied probe destinations.
- No network probing triggered by HTTP requests.
- Internal endpoint addresses omitted from API responses.
- Bounded snapshot size and redirect count.

Run the API without root privileges or network administration
capabilities. Use a dedicated account and protected snapshot files.

Plain HTTP is intended for local development only.
Remote deployment requires a separately configured authenticated
TLS transport and additional resource-limit validation.

The development API is not yet a production-supported service.

## Remaining v0.5.0 work

Historical diagnostics, intelligence, native Home Assistant
integration, MQTT discovery and production service lifecycle
validation are not part of this initial implementation.

## Historical diagnostics extension

The API additionally supports:

- GET /api/v1/history
- GET /api/v1/intelligence

These endpoints are authenticated and read-only.
Use --history to enable access to existing local history.

See [Connectivity Intelligence](connectivity-intelligence.md)
for semantics, limits and failure handling.

## Secure transport extension

The default listener remains loopback-only.
Explicit remote access is supported only with TLS
and the --allow-remote flag.

See [Secure API Transport](secure-api-transport.md)
for certificate trust, deployment requirements,
resource limits and service lifecycle limitations.
