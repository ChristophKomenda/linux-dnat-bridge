# Connectivity Intelligence

Development scope for Linux DNAT Bridge v0.5.0.

## API

Authenticated read-only endpoints:

- GET /api/v1/intelligence
- GET /api/v1/history

Both use the versioned API envelope and stable host UUID.

Enable historical diagnostics by passing --history
to the diagnostics API with the collector's SQLite path.

## Classification

- healthy
- degraded
- unstable
- recovered
- stale
- unsupported

## Default thresholds

- History window: 24 hours.
- Flapping window: 1 hour.
- Flapping threshold: 4 observed healthy/failure transitions.
- Maximum contiguous observation gap: 300 seconds.
- Maximum returned historical rows: 10,000.

## Historical storage

The existing collector owns history writes.
The API opens history in SQLite read-only mode.

Missing, malformed or inaccessible history is reported
as unavailable. Truncated history is explicitly marked.

Current observations remain available without a database.

## Measurement limitations

Sample success rate is not continuous uptime.
Outage duration is a lower-bound estimate of observed failure.

Recovery and flapping are based on observed transitions,
not proof of continuous network availability.

Redirect names identify historical observations.
Reusing a name for a different endpoint requires a new
history lifecycle to avoid mixing unrelated observations.

TCP probes do not establish device identity, application
health or NAT rule ownership. UDP is not monitored.

Adaptive latency baselines are outside this phase because
the existing history schema does not store latency samples.

## Security

No remote probe execution.
No firewall changes.
No API-triggered history writes.
No remotely supplied database paths.

Remote production transport remains outside this phase.
