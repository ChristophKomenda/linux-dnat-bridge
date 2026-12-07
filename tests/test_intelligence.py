import sqlite3
import tempfile
import unittest

from contextlib import closing
from pathlib import Path

from linux_dnat_bridge.intelligence import (
    analyze,
    analyze_redirect,
    historical_report,
    read_history,
)


NOW = 1800000000
OK = "both_reachable"
FAIL = "alias_unreachable"


def classify(current, samples=(), **kwargs):
    return analyze_redirect(
        {"name": "test", "status": current},
        samples,
        NOW,
        **kwargs,
    )


class IntelligenceTests(unittest.TestCase):

    def test_healthy(self):
        result = classify(OK)
        self.assertEqual(result["health"], "healthy")

    def test_degraded(self):
        result = classify(FAIL)
        self.assertEqual(result["health"], "degraded")

    def test_recovery(self):
        result = classify(
            OK, [(NOW - 60, FAIL)]
        )
        self.assertEqual(result["health"], "recovered")
        self.assertTrue(result["recovery_observed"])

    def test_no_recovery_across_gap(self):
        result = classify(
            OK, [(NOW - 3600, FAIL)]
        )
        self.assertFalse(result["recovery_observed"])

    def test_flapping(self):
        result = classify(OK, [
            (NOW - 240, OK),
            (NOW - 180, FAIL),
            (NOW - 120, OK),
            (NOW - 60, FAIL),
        ])
        self.assertTrue(result["flapping_detected"])
        self.assertEqual(result["health"], "unstable")

    def test_no_flapping_across_gaps(self):
        result = classify(OK, [
            (NOW - 2400, OK),
            (NOW - 1800, FAIL),
            (NOW - 1200, OK),
            (NOW - 600, FAIL),
        ])
        self.assertFalse(result["flapping_detected"])

    def test_success_rate(self):
        result = classify(OK, [
            (NOW - 180, OK),
            (NOW - 120, FAIL),
            (NOW - 60, OK),
        ])
        self.assertEqual(
            result["sample_success_rate_percent"], 75.0
        )

    def test_duplicate_current_sample(self):
        result = classify(OK, [(NOW, OK)])
        self.assertEqual(result["sample_count"], 1)

    def test_future_samples_ignored(self):
        result = classify(OK, [(NOW + 60, FAIL)])
        self.assertEqual(result["sample_count"], 1)

    def test_outage_duration(self):
        result = classify(FAIL, [
            (NOW - 180, OK),
            (NOW - 120, FAIL),
            (NOW - 60, FAIL),
        ])
        self.assertEqual(
            result["observed_outage_seconds"], 120.0
        )

    def test_outage_gap(self):
        result = classify(FAIL, [
            (NOW - 3600, FAIL),
            (NOW - 60, FAIL),
        ])
        self.assertEqual(
            result["observed_outage_seconds"], 60.0
        )

    def test_stale(self):
        result = classify(
            OK,
            [(NOW - 60, FAIL)],
            stale=True,
        )
        self.assertEqual(result["health"], "stale")
        self.assertFalse(result["recovery_observed"])

    def test_udp(self):
        result = classify("unsupported_udp")
        self.assertEqual(result["health"], "unsupported")
        self.assertIsNone(
            result["sample_success_rate_percent"]
        )

    def test_udp_breaks_transition(self):
        result = classify(OK, [
            (NOW - 120, FAIL),
            (NOW - 60, "unsupported_udp"),
        ])
        self.assertFalse(result["recovery_observed"])

    def test_last_success(self):
        result = classify(
            FAIL, [(NOW - 60, OK)]
        )
        self.assertEqual(
            result["last_success_at"], NOW - 60
        )

    def test_last_failure(self):
        result = classify(
            OK, [(NOW - 60, FAIL)]
        )
        self.assertEqual(
            result["last_failure_at"], NOW - 60
        )

    def test_disabled_history(self):
        rows, status = read_history(None, NOW)
        self.assertEqual(rows, [])
        self.assertEqual(status, "disabled")


class HistoryTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.path = Path(self.temp.name) / "history.db"

        with closing(sqlite3.connect(self.path)) as db:
            db.execute(
                """
                CREATE TABLE observations (
                    observed_at REAL NOT NULL,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    PRIMARY KEY(observed_at, name)
                )
                """
            )

            db.executemany(
                "INSERT INTO observations VALUES (?, ?, ?)",
                [
                    (NOW - 90000, "test", OK),
                    (NOW - 120, "test", OK),
                    (NOW - 60, "test", FAIL),
                    (NOW, "test", OK),
                    (NOW, "other", OK),
                    (NOW + 60, "test", FAIL),
                ],
            )
            db.commit()

        self.report = {
            "observed_at": NOW,
            "redirects": [
                {"name": "test", "status": OK}
            ],
        }

    def test_missing_database_not_created(self):
        missing = self.path.parent / "missing.db"

        rows, status = read_history(missing, NOW)

        self.assertEqual(rows, [])
        self.assertEqual(status, "unavailable")
        self.assertFalse(missing.exists())

    def test_history_window(self):
        rows, status = read_history(self.path, NOW)

        self.assertEqual(status, "available")
        self.assertEqual(len(rows), 4)

    def test_history_is_read_only(self):
        before = self.path.read_bytes()

        read_history(self.path, NOW)
        analyze(self.report, self.path)

        self.assertEqual(
            before, self.path.read_bytes()
        )

    def test_history_filters_removed_redirects(self):
        report = historical_report(
            self.report, self.path
        )

        self.assertEqual(
            len(report["observations"]), 3
        )

        self.assertTrue(all(
            row["name"] == "test"
            for row in report["observations"]
        ))

    def test_recovery_summary(self):
        result = analyze(self.report, self.path)

        self.assertEqual(
            result["summary"]["recovered_count"], 1
        )

    def test_stale_summary(self):
        result = analyze(
            self.report,
            self.path,
            stale=True,
        )

        self.assertEqual(
            result["summary"]["stale_count"], 1
        )

    def test_invalid_database(self):
        broken = self.path.parent / "broken.db"
        broken.write_text("invalid database")

        rows, status = read_history(broken, NOW)

        self.assertEqual(rows, [])
        self.assertEqual(status, "unavailable")

    def test_empty_configuration(self):
        result = analyze({
            "observed_at": NOW,
            "redirects": [],
        }, self.path)

        self.assertEqual(
            result["summary"]["redirect_count"], 0
        )

    def test_bounded_history(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.executemany(
                "INSERT INTO observations VALUES (?, ?, ?)",
                [
                    (NOW - 1000 - i, "extra", OK)
                    for i in range(10001)
                ],
            )
            db.commit()

        rows, status = read_history(self.path, NOW)

        self.assertEqual(len(rows), 10000)
        self.assertEqual(status, "truncated")


if __name__ == "__main__":
    unittest.main()
