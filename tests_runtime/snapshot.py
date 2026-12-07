import json
import os
import time
from pathlib import Path


def publish(count=1, stale=False, failed=False):
    redirects = []

    for index in range(count):
        name = f"fixture_{index + 1}"

        redirects.append({
            "name": name,
            "status": (
                "alias_unreachable"
                if failed else "both_reachable"
            ),
            "direct": {
                "status": "reachable",
                "latency_ms": 1.5,
            },
            "alias": {
                "status": (
                    "timeout" if failed else "reachable"
                ),
                "latency_ms": (
                    None if failed else 2.5
                ),
            },
        })

    data = {
        "schema_version": 1,
        "observed_at": time.time() - (
            3600 if stale else 0
        ),
        "redirects": redirects,
    }

    path = Path("/fixture/snapshot.json")
    temporary = path.with_suffix(".tmp")

    temporary.write_text(json.dumps(data))
    os.replace(temporary, path)


if __name__ == "__main__":
    publish()
