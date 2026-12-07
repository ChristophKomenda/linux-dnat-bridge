"""Read-only historical connectivity intelligence."""

import math
import sqlite3

from collections import defaultdict
from contextlib import closing
from pathlib import Path


HISTORY_WINDOW = 86400
FLAPPING_WINDOW = 3600
MAX_HISTORY_ROWS = 10000
MAX_OBSERVATION_GAP = 300

HEALTHY = "both_reachable"

FAILURES = {
    "alias_unreachable",
    "direct_unreachable",
    "both_unreachable",
}

KNOWN_STATUSES = FAILURES | {
    HEALTHY,
    "unsupported_udp",
}


def read_history(path, observed_at, window=HISTORY_WINDOW):
    """Read bounded history without creating or changing a database."""

    if path is None:
        return [], "disabled"

    path = Path(path).resolve()

    if not path.is_file():
        return [], "unavailable"

    uri = path.as_uri() + "?mode=ro"

    try:
        with closing(sqlite3.connect(
            uri,
            uri=True,
            timeout=2,
        )) as db:

            db.execute("PRAGMA query_only = ON")

            rows = db.execute(
                """
                SELECT observed_at, name, status
                FROM observations
                WHERE observed_at >= ?
                  AND observed_at <= ?
                ORDER BY observed_at DESC, name ASC
                LIMIT ?
                """,
                (
                    observed_at - window,
                    observed_at,
                    MAX_HISTORY_ROWS + 1,
                ),
            ).fetchall()

    except (sqlite3.Error, OSError):
        return [], "unavailable"

    truncated = len(rows) > MAX_HISTORY_ROWS

    result = []

    for timestamp, name, status in rows[:MAX_HISTORY_ROWS]:
        if (
            type(timestamp) not in (int, float)
            or not math.isfinite(timestamp)
            or not isinstance(name, str)
            or not isinstance(status, str)
            or status not in KNOWN_STATUSES
        ):
            continue

        result.append((timestamp, name, status))

    result.sort(key=lambda row: (row[0], row[1]))

    return result, "truncated" if truncated else "available"


def analyze_redirect(
    redirect,
    history,
    observed_at,
    stale=False,
    history_status="available",
):
    """Classify observed samples without claiming continuous uptime."""

    name = redirect["name"]
    current = redirect["status"]

    samples = {
        timestamp: status
        for timestamp, status in history
        if timestamp <= observed_at
    }

    samples[observed_at] = current
    samples = sorted(samples.items())

    supported = [
        (timestamp, status)
        for timestamp, status in samples
        if status != "unsupported_udp"
    ]

    successes = sum(
        status == HEALTHY
        for _, status in supported
    )

    failures = len(supported) - successes

    success_rate = (
        round(successes / len(supported) * 100, 2)
        if supported else None
    )

    transitions = []
    previous = None

    for timestamp, status in samples:

        if status == "unsupported_udp":
            previous = None
            continue

        if previous is not None:
            previous_at, previous_status = previous

            if (
                timestamp - previous_at <= MAX_OBSERVATION_GAP
                and (previous_status == HEALTHY)
                != (status == HEALTHY)
            ):
                transitions.append((timestamp, status))

        previous = (timestamp, status)

    recent_transitions = [
        transition
        for transition in transitions
        if transition[0] >= observed_at - FLAPPING_WINDOW
    ]

    flapping = len(recent_transitions) >= 4

    outage_since = None

    if current in FAILURES:
        previous_at = observed_at

        for timestamp, status in reversed(samples):
            if status not in FAILURES:
                break

            if previous_at - timestamp > MAX_OBSERVATION_GAP:
                break

            outage_since = timestamp
            previous_at = timestamp

    last_success = next(
        (
            timestamp
            for timestamp, status in reversed(samples)
            if status == HEALTHY
        ),
        None,
    )

    last_failure = next(
        (
            timestamp
            for timestamp, status in reversed(samples)
            if status in FAILURES
        ),
        None,
    )

    recovery = (
        current == HEALTHY
        and bool(transitions)
        and transitions[-1] == (observed_at, HEALTHY)
    )

    if stale:
        health = "stale"
    elif current == "unsupported_udp":
        health = "unsupported"
    elif flapping:
        health = "unstable"
    elif current in FAILURES:
        health = "degraded"
    elif recovery:
        health = "recovered"
    else:
        health = "healthy"

    return {
        "name": name,
        "status": current,
        "health": health,
        "observed_at": observed_at,
        "sample_count": len(supported),
        "successful_samples": successes,
        "failed_samples": failures,
        "sample_success_rate_percent": success_rate,
        "history_status": history_status,
        "transitions_last_hour": len(recent_transitions),
        "flapping_detected": flapping,
        "recovery_observed": recovery and not stale,
        "last_success_at": last_success,
        "last_failure_at": last_failure,
        "observed_outage_since": outage_since,
        "observed_outage_seconds": (
            round(observed_at - outage_since, 2)
            if outage_since is not None else None
        ),
        "stale": stale,
    }


def analyze(report, history_path=None, stale=False):
    """Generate bounded intelligence for configured redirects."""

    observed_at = report["observed_at"]

    history, history_status = read_history(
        history_path,
        observed_at,
    )

    by_name = defaultdict(list)

    for timestamp, name, status in history:
        by_name[name].append((timestamp, status))

    redirects = [
        analyze_redirect(
            redirect,
            by_name[redirect["name"]],
            observed_at,
            stale=stale,
            history_status=history_status,
        )
        for redirect in report["redirects"]
    ]

    return {
        "schema_version": 1,
        "observed_at": observed_at,
        "history_status": history_status,
        "history_window_seconds": HISTORY_WINDOW,
        "flapping_window_seconds": FLAPPING_WINDOW,
        "max_observation_gap_seconds": MAX_OBSERVATION_GAP,
        "redirects": redirects,
        "summary": {
            "redirect_count": len(redirects),
            "healthy_count": sum(
                r["health"] == "healthy" for r in redirects
            ),
            "degraded_count": sum(
                r["health"] == "degraded" for r in redirects
            ),
            "unstable_count": sum(
                r["health"] == "unstable" for r in redirects
            ),
            "recovered_count": sum(
                r["health"] == "recovered" for r in redirects
            ),
            "stale_count": sum(
                r["health"] == "stale" for r in redirects
            ),
            "unsupported_count": sum(
                r["health"] == "unsupported" for r in redirects
            ),
        },
        "limitations": [
            "Sample success rate is not continuous uptime.",
            "Observed outages are lower-bound estimates.",
            "Transitions across large sampling gaps are ignored.",
            "TCP reachability does not prove NAT ownership.",
            "Historical records are associated by redirect name.",
            "UDP connectivity is unsupported.",
        ],
    }


def historical_report(report, history_path=None):
    rows, status = read_history(
        history_path,
        report["observed_at"],
    )

    names = {
        redirect["name"]
        for redirect in report["redirects"]
    }

    return {
        "schema_version": 1,
        "observed_at": report["observed_at"],
        "history_status": status,
        "window_seconds": HISTORY_WINDOW,
        "observations": [
            {
                "observed_at": timestamp,
                "name": name,
                "status": state,
            }
            for timestamp, name, state in rows
            if name in names
        ],
    }
