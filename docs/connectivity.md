# Connectivity diagnostics

Run without root privileges:

    PYTHONPATH=src python3 -m linux_dnat_bridge.diagnostics --config examples/config.toml

Use `--history /path/to/private/history.db` for optional local observations
(retention: 30 days when new observations are stored). Use `--format prometheus`
for exposition text suitable for a separately configured collector.

This is a one-shot TCP diagnostic, not a daemon or HTTP exporter. Both endpoints
being reachable does not prove that they identify the same device. UDP is not
probed. No firewall changes, credentials or application requests are performed.
