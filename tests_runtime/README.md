# Home Assistant Runtime Test Programs

These programs preserve the runtime fixtures used
during the 2026-12-07 ARM64 validation.

Files:

- snapshot.py: synthetic diagnostics generator.
- start_api.py: isolated HTTPS API launcher.
- runtime_probe.py: Home Assistant runtime assertions.

The harness expects an isolated Docker environment
with the following network aliases:

- dnat-api
- ha-test

Required temporary fixture files:

- credentials.json
- cert.pem
- key.pem

Generate new disposable credentials and certificates
for every independent test environment.

The API fixture directory must be writable by the
isolated test process. Do not mount production paths.

Never commit fixture credentials or private keys.

These programs are not a complete standalone
container orchestration runner.

See docs/validation/home-assistant-runtime.md
for the validated scope and limitations.
