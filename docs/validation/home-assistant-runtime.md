# Home Assistant Runtime Validation

## Validation date

2026-12-07

## Test environment

- Raspberry Pi, ARM64 Linux.
- Isolated Docker network.
- Home Assistant Container 2026.11.1.
- Home Assistant Container 2026.12.0.
- Real Linux DNAT Bridge HTTPS diagnostics API.
- Temporary trusted TLS certificate.
- Synthetic connectivity observations.
- No production configuration changes.

## Results

| Home Assistant version | Passed | Failed |
|---|---:|---:|
| 2026.11.1 | 14 | 0 |
| 2026.12.0 | 14 | 0 |
| Total | 28 | 0 |

## Verified behavior

- Home Assistant startup and authentication.
- Verified HTTPS transport and host identity.
- Invalid bearer token rejection.
- Native configuration flow.
- Initial discovery of 23 entities.
- Dynamic discovery of 47 entities.
- Existing entity identity preservation.
- Connectivity sensor behavior.
- Stale observation protection.
- Simulated connectivity failure detection.
- Simulated connectivity recovery.
- Final entity registry consistency.

## Evidence

See ha-runtime-2026-12-07.json for sanitized
machine-readable validation evidence.

The tested commit is recorded in that report.

Runtime fixture programs are retained in tests_runtime/.

## Limitations

This validates Home Assistant Container on ARM64
using synthetic diagnostic observations.

It does not establish:

- Home Assistant OS compatibility.
- HACS installation compatibility.
- Production systemd service lifecycle.
- Multi-host runtime isolation.
- Restart persistence.
- Reauthentication and reconfiguration lifecycle.
- Historical recovery against a real SQLite database.
- Real-world firewall correctness or device identity.

These remain separate validation requirements.

## Security

No production firewall changes were performed.

The integration uses read-only diagnostics endpoints.

Credentials, private keys, raw logs and Home Assistant
configuration databases are excluded from this repository.
