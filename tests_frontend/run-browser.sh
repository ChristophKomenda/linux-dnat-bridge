#!/usr/bin/env bash

set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=${1:?Provide a dedicated evidence directory}
BROWSER=${CHROMIUM_BIN:-chromium}

mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)

python3 - "$ROOT" "$OUT" <<'PYEOF'
import sys
from pathlib import Path

root = Path(sys.argv[1])
out = Path(sys.argv[2])

source = (
    root
    / "custom_components/linux_dnat_bridge/frontend"
    / "linux-dnat-bridge-card.js"
).read_text()

template = (
    root / "tests_frontend/browser-harness.html"
).read_text()

marker = "/* DASHBOARD_SOURCE */"

assert template.count(marker) == 1

assert "</script" not in source.lower()

(out / "browser.html").write_text(
    template.replace(marker, source)
)
PYEOF

for WIDTH in 360 768 1440; do

  echo "=== CHROMIUM ${WIDTH}px ==="

  timeout 90s "$BROWSER" \
    --headless \
    --disable-gpu \
    --disable-background-networking \
    --no-first-run \
    --no-default-browser-check \
    --user-data-dir="$OUT/profile-$WIDTH" \
    --window-size="$WIDTH,1100" \
    --virtual-time-budget=5000 \
    --dump-dom \
    "file://$OUT/browser.html" \
    > "$OUT/dom-$WIDTH.html" \
    2> "$OUT/chromium-$WIDTH.log"

  python3 - "$OUT" "$WIDTH" <<'PYEOF'
import json
import sys

from html.parser import HTMLParser
from pathlib import Path

out = Path(sys.argv[1])
width = sys.argv[2]


class ResultParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.capture = False
        self.content = []

    def handle_starttag(self, tag, attrs):
        if tag == "pre" and dict(attrs).get("id") == "results":
            self.capture = True

    def handle_endtag(self, tag):
        if tag == "pre":
            self.capture = False

    def handle_data(self, data):
        if self.capture:
            self.content.append(data)


parser = ResultParser()

parser.feed(
    (out / f"dom-{width}.html").read_text()
)

result = "".join(parser.content)

assert result.startswith("RESULT_JSON="), (
    "Browser did not return results",
    result,
)

checks = json.loads(
    result.split("=", 1)[1]
)

for check in checks:
    print(check["status"].upper() + ":", check["test"])

(out / f"results-{width}.json").write_text(
    json.dumps(checks, indent=2) + "\n"
)

assert len(checks) >= 24
assert all(
    check["status"] == "passed"
    for check in checks
)

print(f"PASS: {width}px: {len(checks)} checks")
PYEOF

done
