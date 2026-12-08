# Extended Runtime Reliability Evidence

## Validated source

Commit: 87f6ed6187d2936a760dcd31cf2657106ba12f1c

Validation performed on December 8, 2026.

## Results

| Validation | HA 2026.11.1 | HA 2026.12.0 |
|---|---:|---:|
| Multi-host runtime | 10/10 | 10/10 |
| API outage and restart | 4/4 | 4/4 |
| Config entry lifecycle | 9/9 | 9/9 |
| Reauthentication | 6/6 | 6/6 |
| Total | 29/29 | 29/29 |

Combined result: 58/58 runtime checks passed.

## Verified behavior

- Independent host and redirect identities.
- Dynamic discovery from 46 to 70 entities.
- Preservation of existing entity identities.
- Isolation during a complete API outage.
- Automatic recovery following API restoration.
- Persistence across Home Assistant restart.
- Duplicate host configuration rejection.
- Wrong host identity rejection.
- Invalid credential rejection.
- Reconfiguration and reload.
- Entity and device registry cleanup.
- Automatic reauthentication after token rotation.
- Dashboard static resource integrity.

## Core regression

155 core regression tests passed.

The SQLite diagnostics connection lifecycle fix
eliminated the three previously observed unclosed
database ResourceWarnings in the strict local run.

## Machine-readable evidence

- extended-runtime-2026.11.1.json
- extended-runtime-2026.12.0.json

## Scope

Home Assistant Container on ARM64, isolated Docker
networks and synthetic connectivity fixtures.

This report does not establish production firewall
correctness, HAOS compatibility or successful HACS
installation. Static resource integrity is not
equivalent to integrated browser rendering.

No production deployments were performed.
