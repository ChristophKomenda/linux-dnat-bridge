#!/usr/bin/env bash
set -euo pipefail
# All firewall writes occur inside a fresh network namespace.
[[ $(id -u) == 0 ]]
ns="ldb-test-$$"
config=$(mktemp)
server=''
cleanup(){ if [[ -n "$server" ]]; then kill "$server" 2>/dev/null || true; fi; ip netns del "$ns" 2>/dev/null || true; rm -f "$config"; }
trap cleanup EXIT
cat > "$config" <<'TOML'
schema_version = 1
backend = "nftables"
[[redirects]]
name = "test"
source = "10.99.0.30"
destination = "10.99.0.2"
port = 18080
TOML
ip netns add "$ns"
ip -n "$ns" link set lo up
ip -n "$ns" addr add 10.99.0.2/24 dev lo
ip netns exec "$ns" python3 -m http.server 18080 --bind 10.99.0.2 >/dev/null 2>&1 &
server=$!
for i in {1..20}; do if ip netns exec "$ns" curl -fsS --noproxy '*' --max-time 1 http://10.99.0.2:18080/ >/dev/null; then break; fi; sleep .2; done
runtime(){ ip netns exec "$ns" env PYTHONPATH="$PWD/src" python3 -m linux_dnat_bridge.runtime --config "$config" "$@"; }
probe(){ ip netns exec "$ns" curl -fsS --noproxy '*' --max-time 2 http://10.99.0.30:18080/ >/dev/null; }
if probe; then echo 'Alias unexpectedly reachable'; exit 1; fi
runtime apply --execute
probe
runtime apply --execute
probe
runtime remove --execute
if probe; then echo 'Alias unexpectedly reachable after remove'; exit 1; fi
runtime apply --execute
probe
runtime remove --execute
echo 'PASS: isolated TCP redirect, repeat apply, removal, recreation'
