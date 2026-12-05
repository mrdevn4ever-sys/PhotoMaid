"""Synthetic fail-closed controls only; actual retained-byte replay is separate."""
import os
from pathlib import Path
import plistlib
import tempfile

import unittest
from unittest.mock import patch

import yaml
import run_tcc_family_probe as probe


class TCCFamilyTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH', 'F:/HermesOutput/GaleriQ/ConceptA-3b-50/scratch'))
        scratch.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=scratch, prefix='tcc-unit-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.labels = {'ar': 'UNIT-AR', 'ja': 'UNIT-JA'}
        for locale, label in {**self.labels, 'es_419': 'UNIT-INITIAL-DIFFERENT'}.items():
            path = self.root / probe.FAMILY / (locale + '.lproj') / 'Localizable.strings'
            path.parent.mkdir(parents=True)
            path.write_bytes(plistlib.dumps({probe.INITIAL: label,
                probe.REMINDER: label if locale != 'es_419' else 'UNIT-REMINDER-DIFFERENT'}, fmt=plistlib.FMT_BINARY))

    def test_exact_family_is_not_global_or_capture_approval(self):
        result = probe.inventory(self.root, self.labels)
        self.assertTrue(result['scoped_scan_complete'])
        self.assertTrue(result['exact_family_semantically_bound'])
        self.assertFalse(result['global_scan_complete'])
        self.assertFalse(result['capture_use_authorized'])
        self.assertEqual(result['reminder_substitution_negative_locales'], ['es_419'])
        self.assertEqual(result['language_alias_resolution'], 'NOT RUN; no fallback/alias inferred')

    def test_initial_reminder_substitution_rejected(self):
        path = self.root / probe.FAMILY / 'es_419.lproj/Localizable.strings'
        value = plistlib.loads(path.read_bytes())
        value[probe.INITIAL] = value[probe.REMINDER]
        path.write_bytes(plistlib.dumps(value))
        self.assertFalse(probe.inventory(self.root, self.labels)['exact_family_semantically_bound'])

    def test_missing_key_or_unknown_lproj_does_not_disappear(self):
        path = self.root / probe.FAMILY / 'ja.lproj/Localizable.strings'
        path.write_bytes(plistlib.dumps({probe.REMINDER: 'UNIT-JA'}))
        result = probe.inventory(self.root, self.labels)
        self.assertFalse(result['scoped_scan_complete'])
        self.assertFalse(result['exact_family_semantically_bound'])
        self.assertTrue(result['parse_errors'])
        path.unlink()
        self.assertFalse(probe.inventory(self.root, self.labels)['literal_locale_coverage_complete'])

    def test_alternative_initial_key_location_rejected(self):
        path = self.root / probe.FAMILY / 'other.strings'
        path.write_bytes(plistlib.dumps({probe.INITIAL: 'UNIT-ALTERNATIVE'}))
        result = probe.inventory(self.root, self.labels)
        self.assertTrue(result['scoped_scan_complete'])
        self.assertFalse(result['exact_family_semantically_bound'])
        self.assertEqual(len(result['alternative_initial_key_locations']), 1)

    def test_nested_alternative_semantic_key_rejected(self):
        path = self.root / probe.FAMILY / 'other.loctable'
        path.write_bytes(plistlib.dumps({probe.INITIAL: {'ar': 'UNIT-AR', 'ja': 'UNIT-JA'}}))
        result = probe.inventory(self.root, self.labels)
        self.assertTrue(result['scoped_scan_complete'])
        self.assertFalse(result['exact_family_semantically_bound'])
        self.assertEqual(len(result['alternative_initial_key_locations']), 2)

    def test_traversal_failure_is_not_scoped_completeness(self):
        actual = probe.os.scandir
        def failed(path):
            if Path(path).name == 'ja.lproj':
                raise PermissionError('UNIT ONLY')
            return actual(path)
        with patch.object(probe.os, 'scandir', side_effect=failed):
            result = probe.inventory(self.root, self.labels)
        self.assertFalse(result['scoped_scan_complete'])
        self.assertFalse(result['exact_family_semantically_bound'])
        self.assertEqual(result['traversal_errors'][0]['error_type'], 'PermissionError')

    def test_stat_failure_is_not_hidden_by_suffix_filtering(self):
        actual = Path.lstat
        def failed(path):
            if path.name == 'ja.lproj':
                raise PermissionError('UNIT STAT ONLY')
            return actual(path)
        with patch.object(Path, 'lstat', failed):
            result = probe.inventory(self.root, self.labels)
        self.assertFalse(result['scoped_scan_complete'])
        self.assertFalse(result['exact_family_semantically_bound'])
        self.assertEqual(result['traversal_errors'][0]['error_type'], 'PermissionError')

    def test_budget_failure_and_wrong_anchor_rejected(self):
        with patch.object(probe.time, 'monotonic', side_effect=[0, 1000]):
            files, locales, errors = probe.enumerate_family(self.root, 10)
        self.assertEqual(files, [])
        self.assertEqual(errors[0]['error_type'], 'ScanBudgetExceeded')
        self.assertFalse(probe.inventory(self.root, {**self.labels, 'ar': 'UNIT-WRONG'})['exact_family_semantically_bound'])
        for bad in (0, -1, True, 301, float('nan')):
            with self.assertRaises(ValueError):
                probe.inventory(self.root, self.labels, max_seconds=bad)

    def test_scope_preserves_literal_task_and_rejects_other_surfaces(self):
        env = {'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_REF': 'refs/heads/' + probe.broad.BRANCH,
            'GITHUB_WORKFLOW': probe.broad.WORKFLOW, 'REQUESTED_LOCALES': probe.TASK,
            'REQUESTED_DEVICES': 'iphone-medium', 'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_SHA': 'a' * 40}
        self.assertEqual(probe.require_scope(env), env)
        for key, wrong in [('REQUESTED_LOCALES', 'permission-resources'), ('REQUESTED_LOCALES', 'all'),
                           ('GITHUB_EVENT_NAME', 'workflow_call'), ('GITHUB_REF', 'refs/heads/main'),
                           ('GITHUB_RUN_ATTEMPT', '01')]:
            with self.assertRaises(ValueError):
                probe.require_scope({**env, key: wrong})

    def test_workflow_is_exclusive_no_app_simulator_input_or_secrets(self):
        root = Path(__file__).resolve().parents[3]
        flow = yaml.load((root / '.github/workflows/app-store-refresh.yml').read_text(encoding='utf-8'), Loader=yaml.BaseLoader)
        jobs = flow['jobs']
        self.assertEqual(jobs['permission-tcc-family']['if'], "inputs.locales == 'permission-tcc-family'")
        self.assertEqual(jobs['permission-tcc-family']['needs'], 'permission-tcc-family-guard')
        self.assertIn("inputs.locales != 'permission-tcc-family'", jobs['plan']['if'])
        self.assertEqual(jobs['permission-tcc-family']['permissions'], {'contents': 'read'})
        self.assertEqual(jobs['permission-tcc-family']['steps'][-1]['if'], 'always()')
        steps = str(jobs['permission-tcc-family'])
        for forbidden in ['secrets.', 'fastlane', 'testflight', 'xcodebuild', 'simctl boot', 'simctl create', 'gh workflow']:
            self.assertNotIn(forbidden, steps)


if __name__ == '__main__':
    unittest.main(verbosity=2)
