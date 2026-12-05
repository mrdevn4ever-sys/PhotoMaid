"""Offline scope/source/consumer controls; never native calendar approval."""
from copy import deepcopy
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import yaml
import run_calendar_probe as probe


class CalendarProbeTests(unittest.TestCase):
    def setUp(self):
        self.env = {'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_REF': 'refs/heads/' + probe.BRANCH,
                    'GITHUB_WORKFLOW': probe.WORKFLOW, 'REQUESTED_LOCALES': 'calendar-probe',
                    'REQUESTED_DEVICES': 'iphone-medium', 'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1',
                    'GITHUB_SHA': 'a' * 40}

    def value(self, capture=False):
        mode = 'capture-arguments' if capture else 'no-override'
        args = ['/SYNTHETIC/UNIT_ONLY', '-qa-probe-mode', mode]
        if capture:
            args += ['-AppleLanguages', '(ar)', '-AppleLocale', 'ar_SA']
        return {'schema': 1, 'mode': mode, 'arguments': args, 'locale': 'ar_SA',
                'autoupdatingLocale': 'ar_SA', 'preferredLanguages': ['ar'],
                'bundlePreferredLocalizations': ['ar'], 'currentCalendar': 'islamic-umalqura',
                'rows': [{'monthKey': '2026-' + m, 'sectionYear': 2026, 'actualMonthTextTitle': 'UNIT ONLY',
                          'formatterCalendar': 'islamic-umalqura'} for m in ['11', '10', '09', '08']]}

    def test_exact_manual_diagnostic_scope(self):
        self.assertEqual(probe.require_scope(self.env), self.env)
        for key in self.env:
            for bad in ('', None, 'wrong', True, 1):
                changed = {**self.env, key: bad}
                with self.subTest(key=key, bad=bad), self.assertRaises((ValueError, TypeError)):
                    probe.require_scope(changed)

    def test_noncanonical_pins_and_adjacent_tasks_rejected(self):
        for key in ['GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT']:
            for bad in ['0', '01', '-1', '1.0', ' 1']:
                with self.assertRaises(ValueError):
                    probe.require_scope({**self.env, key: bad})
        for bad in ['en', 'all', 'de-DE,ar-SA,ja', 'permission-resources', 'testflight']:
            with self.assertRaises(ValueError):
                probe.require_scope({**self.env, 'REQUESTED_LOCALES': bad})

    def test_exact_product_slices_no_modified_formatter(self):
        source, binding = probe.product_sources(probe.ROOT)
        self.assertEqual(len(binding), 3)
        self.assertIn('f.locale = Locale.current', source)
        self.assertIn('f.setLocalizedDateFormatFromTemplate("LLLLyyyy")', source)
        self.assertNotIn('f.calendar =', source)
        self.assertIn('Calendar(identifier: .gregorian)', source)
        self.assertNotIn('enum MonthState', source)

    def test_recorded_hypothesis_is_not_a_user_setting_or_source_pass(self):
        for override in [False, True]:
            value = self.value(override)
            result = probe.inspect_foundation(value, override)
            self.assertFalse(result['gregorian_hypothesis'])
            value['currentCalendar'] = 'gregorian'
            for row in value['rows']:
                row['formatterCalendar'] = 'gregorian'
            result = probe.inspect_foundation(value, override)
            self.assertTrue(result['gregorian_hypothesis'])
            self.assertEqual(result['galeriq_month_pixels'], 'NOT RUN')
            self.assertTrue(result['settings_user_selection'].startswith('NOT RUN'))

    def test_wrong_language_arguments_source_rows_rejected(self):
        value = self.value()
        for key, wrong in [('schema', True), ('locale', 'ar'), ('autoupdatingLocale', 'ar_SA@calendar=gregorian'),
                           ('preferredLanguages', ['en', 'ar']), ('bundlePreferredLocalizations', ['en']),
                           ('rows', []), ('arguments', value['arguments'] + ['-AppleLocale', 'ar_SA'])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                probe.inspect_foundation({**value, key: wrong}, False)
        for key, wrong in [('sectionYear', True), ('actualMonthTextTitle', ''), ('formatterCalendar', '')]:
            changed = deepcopy(value)
            changed['rows'][0][key] = wrong
            with self.assertRaises(ValueError):
                probe.inspect_foundation(changed, False)

    def test_workflow_is_exclusive_no_product_build_or_account(self):
        workflow = yaml.load((probe.ROOT / '.github/workflows/app-store-refresh.yml').read_text(encoding='utf-8'), Loader=yaml.BaseLoader)
        self.assertEqual(set(workflow['on']), {'workflow_dispatch', 'workflow_call'})
        jobs = workflow['jobs']
        self.assertEqual(jobs['calendar-probe']['if'], "inputs.locales == 'calendar-probe'")
        self.assertEqual(jobs['calendar-probe']['needs'], 'calendar-probe-guard')
        self.assertIn("inputs.locales != 'calendar-probe'", jobs['plan']['if'])
        self.assertEqual(jobs['calendar-probe']['permissions'], {'contents': 'read'})
        self.assertEqual(jobs['calendar-probe']['steps'][-1]['if'], 'always()')
        self.assertNotIn('secrets.', str(jobs['calendar-probe']))
        host = (probe.HERE / 'CalendarProbeHost.swift').read_text(encoding='utf-8')
        ui = (probe.HERE / 'CalendarProbeUITests.swift').read_text(encoding='utf-8')
        self.assertNotIn('PhotoKit', host)
        self.assertIn('settings.launchArguments.isEmpty', ui)
        self.assertIn('settings.launchEnvironment.isEmpty', ui)
        self.assertNotIn('settings.launchArguments =', ui)
        project = yaml.safe_load((probe.HERE / 'calendar-project.yml').read_text(encoding='utf-8'))
        target = project['targets']['CalendarProbeHost']
        self.assertNotIn('resources', target)
        self.assertIn({'path': 'source-binding.json', 'buildPhase': 'resources'}, target['sources'])
        self.assertEqual(target['info']['properties']['CFBundleLocalizations'], ['ar', 'en'])

    def test_native_summary_counts_and_simulator_are_fail_closed(self):
        value = {'result': 'Passed', 'totalTestCount': 3, 'passedTests': 3, 'failedTests': 0,
                 'skippedTests': 0, 'expectedFailures': 0,
                 'devicesAndConfigurations': [{'device': {'deviceId': 'UNIT-ONLY', 'platform': 'iOS Simulator'}}]}
        self.assertEqual(probe.inspect_test_summary(value, 'UNIT-ONLY')['passedTests'], 3)
        for key, bad in [('passedTests', 2), ('skippedTests', 1), ('expectedFailures', 1),
                         ('failedTests', False), ('totalTestCount', True), ('result', 'Failed'),
                         ('devicesAndConfigurations', [])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                probe.inspect_test_summary({**value, key: bad}, 'UNIT-ONLY')
        with self.assertRaises(ValueError):
            probe.inspect_test_summary(value, 'DIFFERENT-UNIT')

    def test_command_timeout_retains_actual_partial_output(self):
        scratch = Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH', 'F:/HermesOutput/GaleriQ/ConceptA-3b-50/scratch'))
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch, prefix='calendar-unit-') as temp:
            log = Path(temp) / 'command.log'
            error = subprocess.TimeoutExpired(['UNIT-ONLY'], 1, output=b'ACTUAL UNIT PARTIAL', stderr=b'UNIT STDERR')
            with patch.object(probe.subprocess, 'run', side_effect=error), self.assertRaises(subprocess.TimeoutExpired):
                probe.command('UNIT-ONLY', log=log)
            self.assertIn('ACTUAL UNIT PARTIAL\nSTDERR:\nUNIT STDERR\nCOMMAND_TIMED_OUT', log.read_text())


if __name__ == '__main__':
    unittest.main(verbosity=2)