"""Verify release metadata consistency."""

import json
import pathlib
import tomllib
import unittest

from linux_dnat_bridge import __version__


class ReleaseMetadataTests(unittest.TestCase):

    def test_version_consistency(self):
        root = pathlib.Path(__file__).resolve().parents[1]

        with (root / "pyproject.toml").open("rb") as file:
            metadata = tomllib.load(file)

        self.assertEqual(
            metadata["project"]["version"],
            __version__,
        )

    def test_valid_version_format(self):
        self.assertRegex(
            __version__,
            r"^\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?$",
        )

    def test_manifest_version_consistency(self):
        root = pathlib.Path(__file__).resolve().parents[1]

        manifest = json.loads(
            (root / "custom_components" /
             "linux_dnat_bridge" /
             "manifest.json").read_text()
        )

        expected = __version__
        import re
        expected = re.sub(
            r"(a|b|rc)(\d+)$",
            r"-\1.\2",
            expected,
        )

        self.assertEqual(
            manifest["version"],
            expected,
        )
