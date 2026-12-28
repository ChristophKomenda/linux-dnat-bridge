# Changelog

## 0.5.2

Maintenance release addressing the follow-up HACS review ([hacs/default#16172](https://github.com/hacs/default/pull/16172)).

- Use Home Assistant OptionsFlowWithReload for native options reloads.
- Remove the redundant config entry update listener to avoid duplicate reloads during reauthentication and reconfiguration.
- Synchronize package and integration versions to 0.5.2.
- No new physical or Home Assistant OS runtime validation is claimed.

## 0.5.1

Maintenance release addressing HACS documentation review feedback
([hacs/default#16172](https://github.com/hacs/default/pull/16172)).

### Documentation

- Clarify HACS/Marketplace installation, including the custom repository fallback.
- Document integration setup, the HTTPS server URL and read-only API token.
- Remove outdated HACS installation status notes from the current documentation.
- Update installation examples and release references to v0.5.1.

### Maintenance

- Synchronize Python package and Home Assistant integration versions to 0.5.1.
- No runtime behavior, API contract, dependencies or security settings changed.
- No new physical installation or production deployment was performed.

Historical v0.5.0 runtime evidence describes the tested revision;
this release does not claim new hardware or Home Assistant OS validation.

## 0.5.0

Stable Connectivity Intelligence & Home Assistant Edition.

### Added

- Native Home Assistant custom integration.
- Read-only HTTPS diagnostics API.
- Bearer authentication and persistent host identity.
- Historical connectivity intelligence.
- Dynamic multi-host entity discovery.
- Native connectivity dashboard.
- HACS-compatible branding and metadata.
- Automated HACS and Hassfest validation.
- Reusable cross-version runtime test runner.
- Machine-readable runtime validation evidence.

### Fixed

- Explicit Home Assistant HTTP dependency.
- Hassfest manifest ordering.
- SQLite diagnostics connection lifecycle.
- SQLite connection closure on success and failure.

### Reliability

- Independent multi-host identities.
- Complete API outage isolation and recovery.
- Home Assistant restart persistence.
- Duplicate and wrong-host configuration rejection.
- Reconfiguration and reload.
- Entity and device registry cleanup.
- Automatic reauthentication following token rotation.

### Validation

- 155 Linux core regression tests.
- 20 Home Assistant client contract tests.
- 18 frontend contract tests.
- 58 extended runtime checks across two HA versions.
- Home Assistant Container 2026.11.1 and 2026.12.0.
- ARM64 isolated Docker environments.
- Zero previously observed SQLite ResourceWarnings
  in the strict local regression run.

### Scope and limitations

Actual HACS installation, default catalog admission,
HAOS, integrated Lovelace rendering and live SQLite
history through HTTPS remain outside the validated scope.

Experimental native nftables mutation remains
experimental and is not recommended for production
migration.

No production deployments were performed.


## 0.5.0rc1

Connectivity Intelligence & Home Assistant Edition.

### Added

- Versioned read-only diagnostics REST API.
- Persistent host identity.
- Bearer authentication and verified HTTPS transport.
- Bounded concurrent connections and request timeouts.
- Atomic collector snapshots.
- Historical connectivity intelligence.
- Sample-based success rates.
- Connection instability and flapping detection.
- Observed outage and recovery information.
- Native Home Assistant custom integration.
- UI configuration, reauthentication and reconfiguration.
- Configurable polling intervals.
- Multi-host entity and device identities.
- Dynamic redirect sensor discovery.
- Privacy-conscious Home Assistant diagnostics.
- English and German configuration dialogs.
- Native responsive connectivity intelligence dashboard.
- HACS-compatible repository metadata.
- Automated frontend contract and Chromium browser tests.
- Sanitized runtime validation reports.

### Validation

- 152 core regression tests.
- 20 Home Assistant client contract tests.
- 18 frontend contract tests.
- 28 initial Home Assistant runtime checks.
- 72 Chromium browser checks.
- 14 additional Home Assistant dashboard runtime checks.
- JavaScript resource integrity verification.

### Limitations

This is a release candidate.

Home Assistant Container compatibility was validated
with synthetic observations on ARM64.

Full HACS installation, Home Assistant OS,
integrated Lovelace browser validation and additional
configuration lifecycle tests remain pending.

MQTT and Infrastructure NOC integration are deferred
to a future release.

Experimental firewall mutation is not recommended
for production migration.

## 0.4.0

First standalone release of the configuration, planning and diagnostics CLI.

- Strict configuration validation and backend selection.
- Read-only iptables/nftables inspection and planning.
- TCP endpoint classification, SQLite observation history and Prometheus text output.
- Experimental native nftables atomic apply/remove and example reconciliation units.
- Packaging and isolated TCP runtime regression gate.

Known limitations: no iptables mutation, persistent rollback history, comprehensive external conflict coordination, verified systemd installation, MQTT or Home Assistant discovery. Experimental runtime is not recommended for production migration.
