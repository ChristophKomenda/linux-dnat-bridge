# Extended Runtime Reliability Validation

Reproducible Home Assistant Container validation using
two independent HTTPS diagnostics API instances.

## Validated versions

- Home Assistant 2026.11.1
- Home Assistant 2026.12.0
- ARM64

## Test coverage

Each version executes 29 runtime checks:

- Multi-host configuration and discovery: 10
- API outage, recovery and restart persistence: 4
- Config entry lifecycle and registry cleanup: 9
- Automatic reauthentication: 6

## Execution

Requirements:

- Linux with Docker
- Python 3, OpenSSL and jq
- Locally available Home Assistant images
- python:3.13-slim image
- Permission to run Docker through sudo

From the repository root:

    WORK="$(pwd)"
    LAB="$(mktemp -d)"
    chmod 700 "$LAB"
    cp -a tests_runtime/extended/. "$LAB/"

    bash "$LAB/run-version.sh" 2026.11.1 "$WORK"
    bash "$LAB/run-version.sh" 2026.12.0 "$WORK"

Run versions sequentially to limit resource usage.

Do not execute the runner directly inside the source
repository. Temporary credentials and runtime data
must remain outside the repository.

## Security boundaries

- Internal Docker networks.
- No published host ports.
- No privileged containers.
- Non-root API processes.
- Disposable host identities and credentials.
- Verified HTTPS using a disposable test CA.
- No production configuration mounts.
- No production firewall configuration changes.

Docker creates and removes its own test networking rules.

The runner attempts to remove its test containers
and network on exit. Temporary fixture files remain
available locally for diagnostics.

Never publish temporary credentials, private keys,
Home Assistant storage or session tokens.

## Limitations

These tests use synthetic connectivity observations.

They validate the integration lifecycle and HTTPS API
interaction, not production firewall correctness.

Home Assistant OS, actual HACS installation,
integrated Lovelace rendering and live SQLite history
through the HTTPS API are separate validation scopes.
