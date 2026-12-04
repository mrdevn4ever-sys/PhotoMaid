"""Pure offline scope/runtime/workflow controls; never native permission proof."""
from copy import deepcopy
from pathlib import Path
import re
import unittest

import yaml
import run_permission_resource_probe as probe


class ProbeScopeTests(unittest.TestCase):
    def setUp(self):
        self.env = {'GITHUB_EVENT_NAME': 'workflow_dispatch',
                    'GITHUB_REF': 'refs/heads/hermes/store-concept-a-en',
                    'GITHUB_WORKFLOW': probe.WORKFLOW,
                    'REQUESTED_LOCALES': 'permission-resources',
                    'REQUESTED_DEVICES': 'iphone-medium',
                    'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1',
                    'GITHUB_SHA': 'a' * 40}

    def test_exact_scope_is_purely_accepted(self):
        self.assertEqual(probe.require_scope(self.env), self.env)

    def test_each_required_pin_is_fail_closed(self):
        for key in self.env:
            for bad in ('', 'wrong', None):
                value = deepcopy(self.env)
                value[key] = bad
                with self.subTest(key=key, bad=bad), self.assertRaises((ValueError, TypeError)):
                    probe.require_scope(value)

    def test_malformed_positive_numbers_are_not_repaired(self):
        for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'):
            for bad in ('0', '01', '-1', '1.0', ' 1', '1 ', True, 1):
                value = deepcopy(self.env)
                value[key] = bad
                with self.subTest(key=key, bad=bad), self.assertRaises((ValueError, TypeError)):
                    probe.require_scope(value)

    def test_no_other_event_ref_or_workflow_may_enter(self):
        for key, bad in (('GITHUB_EVENT_NAME', 'workflow_call'),
                         ('GITHUB_EVENT_NAME', 'push'),
                         ('GITHUB_REF', 'refs/heads/main'),
                         ('GITHUB_REF', 'refs/heads/claude/v1.1'),
                         ('GITHUB_WORKFLOW', 'iOS CI'),
                         ('REQUESTED_LOCALES', 'de-DE,ar-SA,ja')):
            value = deepcopy(self.env)
            value[key] = bad
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                probe.require_scope(value)


class ProbeRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.row = {'identifier': probe.RUNTIME, 'isAvailable': True, 'version': '26.4.1',
                    'bundlePath': '/SYNTHETIC/Runtime.simruntime', 'buildversion': 'UNIT-ONLY'}

    def test_exact_actual_minor_patch_is_preserved(self):
        self.assertEqual(probe.select_runtime({'runtimes': [self.row]}), self.row)

    def test_missing_duplicate_or_nearby_runtime_rejected(self):
        for rows in ([], [self.row, self.row], [{**self.row, 'version': '26.5'}],
                     [{**self.row, 'identifier': probe.RUNTIME + '1'}],
                     [{**self.row, 'isAvailable': 1}], [{**self.row, 'isAvailable': False}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                probe.select_runtime({'runtimes': rows})

    def test_wrong_container_rejected(self):
        for value in (None, [], {}, {'runtimes': None}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                probe.select_runtime(value)


class WorkflowCandidateTests(unittest.TestCase):
    def test_new_diagnostic_is_exclusive_and_retains_evidence_on_failure(self):
        candidate = Path(__file__).resolve().parents[3] / '.github/workflows/app-store-refresh.yml'
        workflow = yaml.load(candidate.read_text(encoding='utf-8'), Loader=yaml.BaseLoader)
        jobs = workflow['jobs']
        self.assertEqual(jobs['permission-resources-guard']['if'], "inputs.locales == 'permission-resources'")
        self.assertEqual(jobs['permission-resources']['if'], "inputs.locales == 'permission-resources'")
        self.assertIn("inputs.locales != 'permission-resources'", jobs['plan']['if'])
        self.assertEqual(jobs['permission-resources']['needs'], 'permission-resources-guard')
        self.assertEqual(jobs['permission-resources']['permissions'], {'contents': 'read'})
        self.assertEqual(jobs['permission-resources']['runs-on'], 'macos-26')
        self.assertEqual(jobs['permission-resources']['steps'][-1]['if'], 'always()')
        steps = '\n'.join(step.get('run', '') for step in jobs['permission-resources']['steps'])
        self.assertIn('run_permission_resource_probe.py', steps)
        for command in ('xcodebuild', 'simctl boot', 'simctl create', 'fastlane', 'testflight', 'gh workflow'):
            self.assertNotIn(command, steps)
        self.assertNotIn('secrets.', str(jobs['permission-resources']))

    def test_dispatch_surface_and_capture_routes_stay_read_only(self):
        root = Path(__file__).resolve().parents[3]
        candidate = yaml.load((root / '.github/workflows/app-store-refresh.yml').read_text(encoding='utf-8'), Loader=yaml.BaseLoader)
        self.assertEqual(set(candidate['on']), {'workflow_dispatch', 'workflow_call'})
        self.assertEqual(set(candidate['on']['workflow_dispatch']['inputs']), {'locales', 'devices'})
        self.assertEqual(candidate['permissions'], {'contents': 'read'})
        self.assertEqual(candidate['concurrency']['cancel-in-progress'], 'false')
        self.assertEqual(candidate['jobs']['english-call']['if'], "inputs.locales == 'en'")
        self.assertEqual(candidate['jobs']['capture']['needs'], ['plan', 'fixture'])
        self.assertEqual(candidate['jobs']['capture'].get('permissions', candidate['permissions']), {'contents': 'read'})
        guard = candidate['jobs']['permission-resources-guard']['steps'][0]['run']
        for pin in ('workflow_dispatch', 'refs/heads/hermes/store-concept-a-en', 'permission-resources', 'iphone-medium'):
            self.assertIn(pin, guard)
        for command in ('fastlane', 'testflight', 'secrets.'):
            self.assertNotIn(command, str(candidate['jobs']['permission-resources']))



if __name__ == '__main__':
    unittest.main(verbosity=2)
