# Copyright (c) 2026 Francesco Pira
# GNU General Public License v3.0+ (see LICENSE)
"""Regression tests for poof state decisions and noninteractive CLI arguments."""
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('poof_module', Path(__file__).parents[2] / 'plugins/modules/poof.py')
poof = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(poof)


class Exit(Exception):
    def __init__(self, result):
        self.result = result


class Module:
    def __init__(self, name, state='present', check=False, versions='1.0.0', root='', failure=None):
        self.params = dict(name=name, state=state, executable='poof', github_token=None)
        self.check_mode = check
        self.versions = versions
        self.root = root
        self.failure = failure
        self.calls = []

    def get_bin_path(self, *args, **kwargs):
        return '/poof'

    def run_command(self, args, **kwargs):
        self.calls.append(args[1:])
        if args[1] == 'list':
            return 0, ('owner/repo  ' + self.versions if self.versions else ''), ''
        if args[1] == 'info':
            return 0, f'Data dir : {self.root}/data\nBin dir : {self.root}/bin\n', ''
        if args[1] == self.failure:
            return 1, '', 'failed'
        return 0, '', ''

    def exit_json(self, **result):
        raise Exit(result)

    def fail_json(self, **result):
        raise Exit(dict(failed=True, **result))


class StateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.binary = self.root / 'data/github.com/owner/repo/1.0.0/tool'
        self.binary.parent.mkdir(parents=True)
        self.binary.write_text('#!/bin/sh\n')
        self.binary.chmod(0o755)
        (self.root / 'bin').mkdir()
        (self.root / 'bin/tool').symlink_to(self.binary)

    def run_state(self, name='owner/repo@v1.0.0', **kwargs):
        module = Module(name, root=str(self.root), **kwargs)
        with patch.object(poof, 'AnsibleModule', return_value=module), patch.object(
            poof, 'fetch_url', return_value=(io.BytesIO(json.dumps({'tag_name': 'v1.0.0'}).encode()), {'status': 200})
        ):
            with self.assertRaises(Exit) as result:
                poof.run_module()
        return result.exception.result, module.calls

    def test_pinned_present_is_idempotent(self):
        result, calls = self.run_state(check=True)
        self.assertFalse(result['changed'])
        self.assertEqual(calls, [['list'], ['info']])

    def test_pinned_absent_normalizes_tag_and_confirms(self):
        result, calls = self.run_state(state='absent')
        self.assertTrue(result['changed'])
        self.assertIn(['uninstall', 'owner/repo', '--yes', '--version', '1.0.0'], calls)

    def test_unpinned_absent_removes_all(self):
        _, calls = self.run_state(name='owner/repo', state='absent')
        self.assertIn(['uninstall', 'owner/repo', '--yes', '--all'], calls)

    def test_missing_install_uses_tag_option_and_normalized_use(self):
        _, calls = self.run_state(versions='')
        self.assertIn(['install', 'owner/repo', '--tag', 'v1.0.0'], calls)
        self.assertIn(['use', 'owner/repo', '1.0.0'], calls)

    def test_use_failure_is_reported(self):
        (self.root / 'bin/tool').unlink()
        result, _ = self.run_state(failure='use')
        self.assertTrue(result['failed'])

    def test_missing_link_is_restored(self):
        (self.root / 'bin/tool').unlink()
        result, calls = self.run_state()
        self.assertTrue(result['changed'])
        self.assertIn(['use', 'owner/repo', '1.0.0'], calls)

    def test_other_version_link_requires_switch(self):
        (self.root / 'bin/tool').unlink()
        (self.root / 'bin/tool').symlink_to(self.binary.parent.parent / '2.0.0/tool')
        result, calls = self.run_state(check=True, versions='1.0.0, 2.0.0')
        self.assertTrue(result['changed'])
        self.assertEqual(calls, [['list'], ['info']])

    def test_latest_check_is_idempotent(self):
        result, _ = self.run_state(name='owner/repo', state='latest', check=True)
        self.assertFalse(result['changed'])

    def test_missing_latest_check_does_not_mutate(self):
        result, calls = self.run_state(name='owner/repo', state='latest', check=True, versions='')
        self.assertTrue(result['changed'])
        self.assertEqual(calls, [['list'], ['info']])

    def test_latest_rejects_pin(self):
        result, calls = self.run_state(state='latest')
        self.assertTrue(result['failed'])
        self.assertEqual(calls, [])

    def test_invalid_specs(self):
        for spec in ['owner/repo@', 'owner/repo@../bad', 'owner/repo@..', 'invalid']:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                poof.parse_package_spec(spec)


if __name__ == '__main__':
    unittest.main()
