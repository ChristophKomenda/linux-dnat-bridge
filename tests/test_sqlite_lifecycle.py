"""Regression tests for SQLite connection ownership."""

import sqlite3
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from linux_dnat_bridge.diagnostics import store


class SQLiteLifecycleTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "history.db"

    def report(self):
        return {
            "observed_at": 100,
            "redirects": [
                {
                    "name": "device",
                    "status": "both_reachable",
                }
            ],
        }

    def test_connection_closed_after_success(self):
        connection = sqlite3.connect(self.path)
        self.addCleanup(connection.close)

        with patch(
            "linux_dnat_bridge.diagnostics.sqlite3.connect",
            return_value=connection,
        ):
            store(self.path, self.report())

        with self.assertRaises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")

        verification = sqlite3.connect(self.path)
        self.addCleanup(verification.close)

        self.assertEqual(
            verification.execute(
                "SELECT count(*) FROM observations"
            ).fetchone()[0],
            1,
        )

    def test_connection_closed_after_failure(self):
        connection = sqlite3.connect(self.path)
        self.addCleanup(connection.close)

        report = self.report()
        report["redirects"][0]["status"] = None

        with patch(
            "linux_dnat_bridge.diagnostics.sqlite3.connect",
            return_value=connection,
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                store(self.path, report)

        with self.assertRaises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")

        verification = sqlite3.connect(self.path)
        self.addCleanup(verification.close)

        self.assertEqual(
            verification.execute(
                "SELECT count(*) FROM observations"
            ).fetchone()[0],
            0,
        )


if __name__ == "__main__":
    unittest.main()
