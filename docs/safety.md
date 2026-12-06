# Safety boundaries

The initial implementation is strictly read-only.

- No firewall modifications.
- No IP forwarding changes.
- No PREROUTING or FORWARD chain changes.
- No changes to Docker-managed rules.
- No privilege escalation.
- No remote or public IP redirects.
- No shell execution from configuration.
- No automatic production deployment.

The intended runtime scope is host-local OUTPUT DNAT.

Configuration validation is not a substitute for runtime
conflict detection against existing firewall rules.

Future firewall backends must provide explicit rule ownership,
locking, verification and rollback before production use.

This tool is not an Ethernet bridge and does not provide
cross-subnet discovery or unrestricted network access.
