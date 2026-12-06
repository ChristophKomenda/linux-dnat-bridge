# Security

Report suspected vulnerabilities privately through GitHub private vulnerability
reporting if enabled. Do not include credentials or production firewall dumps.
Only trusted administrators may supply configuration or execute the runtime.
The runtime requires root and must be installed in a root-owned environment.
Foreign firewall managers are not coordinated; use an isolated namespace for tests.

## Release boundaries

The supported standalone CLI is read-only with respect to firewall state. The
optional native nftables runtime remains experimental in 0.4.0. Do not execute
it against production firewall configurations or untrusted configuration files.
Do not run a privileged Python interpreter from a directory writable by an
untrusted user. Use a dedicated root-owned installation for privileged use.
No claim of a completed independent security audit is made.
