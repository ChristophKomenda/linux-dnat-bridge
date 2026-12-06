import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from linux_dnat_bridge.cli import main


class CliTests(unittest.TestCase):

    def test_validate(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main([
                "--config", "examples/config.toml",
                "validate",
            ])
        self.assertEqual(result, 0)
        self.assertIn("Valid configuration", output.getvalue())

    def test_plan_is_read_only(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main([
                "--config", "examples/config.toml",
                "plan",
            ])
        self.assertEqual(result, 0)
        plan = json.loads(output.getvalue())
        self.assertTrue(plan["dry_run"])
        self.assertEqual(plan["scope"], "host-local-output")
        self.assertEqual(len(plan["redirects"]), 1)

    def test_missing_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "missing.toml")
            with contextlib.redirect_stderr(io.StringIO()):
                result = main(["--config", path, "validate"])
            self.assertEqual(result, 2)

    def test_invalid_toml(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.toml"
            path.write_text("invalid = [")
            with contextlib.redirect_stderr(io.StringIO()):
                result = main([
                    "--config", str(path), "validate"
                ])
            self.assertEqual(result, 2)
