#!/usr/bin/env bash

set -euo pipefail
umask 077

VERSION="${1:?Home Assistant version required}"
WORK="${2:?Repository required}"
ROOT="$(cd "$(dirname "$0")" && pwd)"

case "$VERSION" in
  2026.11.1|2026.12.0) ;;
  *) echo "Unsupported test version"; exit 1 ;;
esac

LAB="$(mktemp -d "$ROOT/ha-$VERSION-XXXXXXXX")"

ID="$(basename "$LAB")"
NET="dnat-$ID-net"
HA="dnat-$ID-ha"
HOST_A="dnat-$ID-a"
HOST_B="dnat-$ID-b"

IMAGE="ghcr.io/home-assistant/home-assistant:$VERSION"

cleanup() {
  set +e

  for NAME in "$HA" "$HOST_A" "$HOST_B"; do
    if [ "$(sudo docker inspect "$NAME" \
      --format '{{index .Config.Labels "purpose"}}' \
      2>/dev/null)" = "dnat-cross-version" ]; then

      sudo docker rm -f "$NAME" >/dev/null
    fi
  done

  if [ "$(sudo docker network inspect "$NET" \
    --format '{{index .Labels "purpose"}}' \
    2>/dev/null)" = "dnat-cross-version" ]; then

    sudo docker network rm "$NET" >/dev/null
  fi
}

trap cleanup EXIT

echo "=== TEST VERSION $VERSION ==="

sudo docker image inspect "$IMAGE" >/dev/null
sudo docker image inspect python:3.13-slim >/dev/null

mkdir -p \
  "$LAB/a" \
  "$LAB/b" \
  "$LAB/trust" \
  "$LAB/results" \
  "$LAB/ha/custom_components"

cp -a \
  "$WORK/custom_components/linux_dnat_bridge" \
  "$LAB/ha/custom_components/"

printf 'default_config:\n' \
  > "$LAB/ha/configuration.yaml"

echo "=== GENERATE DISPOSABLE CERTIFICATES ==="

openssl req \
  -x509 -newkey rsa:2048 -nodes \
  -days 2 \
  -subj "/CN=DNAT Runtime Test CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -keyout "$LAB/ca.key" \
  -out "$LAB/trust/ca.crt" \
  2>/dev/null

for INSTANCE in a b; do

  DIR="$LAB/$INSTANCE"
  ALIAS="dnat-$INSTANCE"

  python3 - "$DIR" <<'PY'
import json
import secrets
import sys
import uuid
from pathlib import Path

path = Path(sys.argv[1]) / "credentials.json"

path.write_text(json.dumps({
    "host_id": str(uuid.uuid4()),
    "token": secrets.token_hex(32),
    "password": secrets.token_urlsafe(32),
}))
PY

  openssl req \
    -new -newkey rsa:2048 -nodes \
    -subj "/CN=$ALIAS" \
    -keyout "$DIR/key.pem" \
    -out "$DIR/request.csr" \
    2>/dev/null

  printf \
    'subjectAltName=DNS:%s\nextendedKeyUsage=serverAuth\n' \
    "$ALIAS" > "$DIR/extensions.cnf"

  openssl x509 \
    -req \
    -in "$DIR/request.csr" \
    -CA "$LAB/trust/ca.crt" \
    -CAkey "$LAB/ca.key" \
    -CAcreateserial \
    -days 2 \
    -extfile "$DIR/extensions.cnf" \
    -out "$DIR/cert.pem" \
    2>/dev/null

  cp "$LAB/trust/ca.crt" "$DIR/ca.crt"

done

echo "=== CREATE INTERNAL NETWORK ==="

sudo docker network create \
  --internal \
  --label purpose=dnat-cross-version \
  "$NET" >/dev/null

echo "=== START ISOLATED API HOSTS ==="

for INSTANCE in a b; do

  sudo docker run -d \
    --name "dnat-$ID-$INSTANCE" \
    --user "$(id -u):$(id -g)" \
    --network "$NET" \
    --network-alias "dnat-$INSTANCE" \
    --label purpose=dnat-cross-version \
    --cap-drop ALL \
    --security-opt no-new-privileges \
    --memory 256m \
    --cpus 0.5 \
    -v "$WORK/src:/app/src:ro" \
    -v "$WORK/tests_runtime:/app/tests_runtime:ro" \
    -v "$LAB/$INSTANCE:/fixture" \
    -e PYTHONPATH=/app/src \
    python:3.13-slim \
    python /app/tests_runtime/start_api.py

done

echo "=== START HOME ASSISTANT $VERSION ==="

sudo docker run -d \
  --name "$HA" \
  --network "$NET" \
  --network-alias ha-test \
  --label purpose=dnat-cross-version \
  --security-opt no-new-privileges \
  --memory 2g \
  --cpus 2 \
  -v "$LAB/ha:/config" \
  -v "$LAB/trust/ca.crt:/usr/local/share/ca-certificates/dnat-test-ca.crt:ro" \
  --entrypoint /bin/sh \
  "$IMAGE" \
  -ec '
    update-ca-certificates

    CERTIFI="$(python -m certifi)"

    if ! grep -Fq "$(cat /usr/local/share/ca-certificates/dnat-test-ca.crt)" "$CERTIFI"; then
      cat /usr/local/share/ca-certificates/dnat-test-ca.crt >> "$CERTIFI"
    fi

    exec python -m homeassistant --config /config
  '

echo "=== VERIFY ISOLATION ==="

sudo docker network inspect "$NET" |
  jq -e '.[0].Internal == true'

for NAME in "$HA" "$HOST_A" "$HOST_B"; do

  sudo docker inspect "$NAME" |
    jq -e --arg net "$NET" '
      .[0] |
      .Config.Labels.purpose == "dnat-cross-version" and
      .HostConfig.Privileged == false and
      ((.HostConfig.PortBindings // {}) | length) == 0 and
      (.NetworkSettings.Networks | keys) == [$net]
    '

done

echo "=== WAIT FOR HOME ASSISTANT ==="

sudo docker exec -i "$HA" python - <<'PY'
import time
import urllib.request

for attempt in range(90):
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:8123/api/onboarding",
            timeout=5,
        ) as response:
            assert response.status == 200
        print("PASS: Home Assistant ready")
        break
    except OSError:
        if attempt == 89:
            raise
        time.sleep(2)
PY

probe() {

  FILE="$1"
  shift

  if [ "$FILE" = "reauth_probe.py" ]; then
    FIXTURE_MOUNTS=(
      -v "$LAB/b:/lab-fixtures:ro"
    )
  else
    FIXTURE_MOUNTS=(
      -v "$LAB/a:/lab-fixtures/a"
      -v "$LAB/b:/lab-fixtures/b"
    )
  fi

  sudo docker run --rm \
    --network "$NET" \
    --user "$(id -u):$(id -g)" \
    --cap-drop ALL \
    --security-opt no-new-privileges \
    --memory 512m \
    --cpus 1 \
    "${FIXTURE_MOUNTS[@]}" \
    -v "$LAB/results:/lab-results" \
    -v "$LAB/ha/custom_components:/config/custom_components:ro" \
    -v "$ROOT/probes/$FILE:/probe.py:ro" \
    --entrypoint python \
    "$IMAGE" \
    /probe.py "$@"
}

refresh() {
  python3 - "$LAB" <<'PY'
import json
import sys
import time
from pathlib import Path

for host in ("a", "b"):
    path = Path(sys.argv[1]) / host / "snapshot.json"
    data = json.loads(path.read_text())
    data["observed_at"] = time.time()
    temporary = path.with_suffix(".refresh.tmp")
    temporary.write_text(json.dumps(data))
    temporary.replace(path)
PY
}

echo "=== MULTI-HOST VALIDATION ==="

probe multihost_probe.py

echo "=== OUTAGE AND RESTART VALIDATION ==="

refresh
probe lifecycle_probe.py baseline

sudo docker stop "$HOST_A"
probe lifecycle_probe.py outage

sudo docker start "$HOST_A"

sleep 3
refresh

probe lifecycle_probe.py recovery

refresh
sudo docker restart "$HA"

probe lifecycle_probe.py restart

echo "=== CONFIG ENTRY VALIDATION ==="

refresh
probe config_entry_probe.py

echo "=== REAUTHENTICATION VALIDATION ==="

refresh
probe reauth_probe.py baseline

python3 - "$LAB/b/credentials.json" <<'PY'
import json
import secrets
import sys
from pathlib import Path

path = Path(sys.argv[1])
data = json.loads(path.read_text())
data["token"] = secrets.token_hex(32)

temporary = path.with_suffix(".tmp")
temporary.write_text(json.dumps(data))
temporary.chmod(0o600)
temporary.replace(path)

print("PASS: Disposable token rotated")
PY

sudo docker restart "$HOST_B"

sleep 3

probe reauth_probe.py reauth

echo "=== COLLECT VERSION EVIDENCE ==="

jq -s '
  flatten |
  {
    total: length,
    passed: map(select(.status == "passed")) | length,
    checks: .
  }
' \
  "$LAB/results/multihost.json" \
  "$LAB/results/lifecycle-baseline.json" \
  "$LAB/results/lifecycle-outage.json" \
  "$LAB/results/lifecycle-recovery.json" \
  "$LAB/results/lifecycle-restart.json" \
  "$LAB/results/config-entry-lifecycle.json" \
  "$LAB/results/reauthentication.json" \
  > "$LAB/results/summary.json"

jq -e '
  .total == 29 and .passed == 29
' "$LAB/results/summary.json"

IMAGE_ID="$(sudo docker image inspect "$IMAGE" \
  --format '{{.Id}}')"

jq \
  --arg version "$VERSION" \
  --arg commit "$(git -C "$WORK" rev-parse HEAD)" \
  --arg image "$IMAGE_ID" \
  --arg architecture "$(uname -m)" \
  '. + {
    home_assistant: $version,
    source_commit: $commit,
    image_id: $image,
    architecture: $architecture
  }' \
  "$LAB/results/summary.json" \
  > "$ROOT/evidence-$VERSION.json"

echo "=== VERSION $VERSION VALIDATED ==="
echo "Evidence: $ROOT/evidence-$VERSION.json"
echo "Test containers will be cleaned up."
