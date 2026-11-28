# Copyright (c) 2026 Francesco Pira
# GNU General Public License v3.0+ (see LICENSE)
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('release', Path(__file__).parents[2] / 'scripts/check_release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseTests(unittest.TestCase):
    def test_matching_tag(self):
        release.check_release('refs/tags/v1.0.0', '1.0.0')

    def test_mismatched_tags(self):
        for ref in ['refs/tags/v1.0.1', 'refs/tags/vgarbage', 'refs/tags/1.0.0']:
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                release.check_release(ref, '1.0.0')

    def test_branch(self):
        release.check_release('refs/heads/main', '1.0.0')
