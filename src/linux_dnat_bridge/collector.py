"""Collect configured diagnostics into an atomic local snapshot."""

import argparse
import json
import os
import tempfile
from pathlib import Path

from .config import load_config
from .diagnostics import diagnose, store


def write_snapshot(path, report):
    path = Path(path)
    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".diagnostics-",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(report, handle, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary, path)

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def collect(config_path, snapshot_path, history_path=None):
    report = diagnose(load_config(config_path))

    if history_path is not None:
        store(history_path, report)

    write_snapshot(snapshot_path, report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--history", type=Path)
    args = parser.parse_args(argv)

    collect(args.config, args.snapshot, args.history)


if __name__ == "__main__":
    main()
