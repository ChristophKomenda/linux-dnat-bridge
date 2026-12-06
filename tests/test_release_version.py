import pathlib
import tomllib
import unittest
from linux_dnat_bridge import __version__

class ReleaseMetadataTests(unittest.TestCase):
    def test_version_consistency(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        with (root / 'pyproject.toml').open('rb') as f:
            self.assertEqual(tomllib.load(f)['project']['version'], __version__)
        self.assertEqual(__version__, '0.4.0')
