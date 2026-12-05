"""Portable in-memory contract controls; no native calendar/Store approval."""
from copy import deepcopy
from pathlib import Path
import json
import os
import struct
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import yaml

import run_calendar_user_selection_probe as probe


class CalendarUserSelectionTests(unittest.TestCase):
    def value(self, capture=False):
        mode = 'capture-arguments' if capture else 'no-override'
        args = ['/SYNTHETIC/UNIT_ONLY', '-qa-probe-mode', mode]
        if capture:
            args += ['-AppleLanguages', '(ar)', '-AppleLocale', 'ar_SA']
        return {'schema': 1, 'mode': mode, 'arguments': args, 'sourceBinding': {'UNIT': 'ONLY'},
                'locale': 'ar_SA', 'autoupdatingLocale': 'ar_SA', 'preferredLanguages': ['ar'],
                'bundlePreferredLocalizations': ['ar'], 'currentCalendar': 'islamic-umalqura',
                'autoupdatingCalendar': 'islamic-umalqura',
                'rows': [{'monthKey': '2026-' + m, 'sectionYear': 2026,
                          'actualMonthTextTitle': 'UNIT ONLY ١٤٤٨ هـ', 'formatterCalendar': 'islamic-umalqura'}
                         for m in ['11', '10', '09', '08']]}

    def selection(self, selected=False, phase='after-selection'):
        return {'schema': 1, 'phase': phase, 'identifier': 'GREGORIAN_CALENDAR', 'label': 'الميلادي',
                'role': 'Cell', 'hittable': True, 'selectedBefore': selected, 'selectedAfter': selected,
                'didTap': not selected if phase == 'after-selection' else False,
                'tapStarted': 100 if phase == 'after-selection' and not selected else None, 'observedAt': 105,
                'frame': {'x': 20.0, 'y': 171.3, 'width': 362.0, 'height': 55.0},
                'settingsArguments': [], 'settingsEnvironmentIsEmpty': True}

    def ax(self, selected=False):
        return ("Window (Main), 0xUNIT, {{0.0, 0.0}, {402.0, 874.0}}\n"
                "Cell, 0xUNIT, {{20.0, 171.3}, {362.0, 55.0}}, identifier: 'GREGORIAN_CALENDAR', label: 'الميلادي'" +
                (', Selected' if selected else '') + '\nPath to element:\n').encode()

    def header(self):
        # Header-only SYNTHETIC input tests the structural consumer, never pixels.
        return b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>IIBB', 1206, 2622, 8, 6) + b'UNIT_ONLY'

    def test_real_loader_to_consumer_has_plain_objects_and_rejects_duplicate_keys(self):
        scratch = Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH', os.environ.get('TMPDIR', tempfile.gettempdir())))
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch, prefix='calendar-json-UNIT-') as temp:
            path = Path(temp) / 'unit-only.json'
            path.write_text(json.dumps(self.value(), ensure_ascii=False), encoding='utf-8')
            value = probe.load(path)
            self.assertIs(type(value), dict)
            self.assertIs(type(value['sourceBinding']), dict)
            self.assertIs(type(value['rows'][0]), dict)
            self.assertTrue(probe.inspect_foundation(value, False, {'UNIT': 'ONLY'})['exact_ar_ar_SA'])
            path.write_text(json.dumps(self.selection(), ensure_ascii=False), encoding='utf-8')
            self.assertFalse(probe.inspect_selection(probe.load(path), 'after-selection', self.ax(), self.header())['observed_selection'])
            for raw in ['{"schema":1,"schema":1}', '{"outer":{"x":1,"x":2}}', '{"x":NaN}']:
                path.write_text(raw, encoding='utf-8')
                with self.assertRaises(ValueError): probe.load(path)

    def test_actual_setting_may_be_ineffective_without_becoming_a_pass(self):
        for selected in [False, True]:
            result = probe.inspect_selection(self.selection(selected), 'after-selection', self.ax(selected), self.header())
            self.assertIs(result['observed_selection'], selected)
            self.assertEqual(result['source_visual'], 'NOT RUN')
            self.assertTrue(result['effective_foundation_calendar'].startswith('NOT RUN'))

    def test_foundation_modes_and_source_binding(self):
        for capture in [False, True]:
            value = self.value(capture)
            result = probe.inspect_foundation(value, capture, {'UNIT': 'ONLY'})
            self.assertTrue(result['exact_ar_ar_SA'])
            self.assertFalse(result['effective_gregorian_with_consistent_years'])
            self.assertEqual(result['galeriq_month_pixels'], 'NOT RUN')
            with self.assertRaisesRegex(ValueError, 'product-source binding'):
                probe.inspect_foundation(value, capture, {'UNIT': 'CHANGED'})
            with self.assertRaisesRegex(ValueError, 'schema/mode'):
                probe.inspect_foundation(value, not capture, {'UNIT': 'ONLY'})

    def test_ar_SA_calendar_extension_is_recorded_not_repaired(self):
        value = self.value()
        value['locale'] = value['autoupdatingLocale'] = 'ar_SA@calendar=gregorian'
        value['currentCalendar'] = value['autoupdatingCalendar'] = 'gregorian'
        for row in value['rows']:
            row['formatterCalendar'] = 'gregorian'
            row['actualMonthTextTitle'] = 'UNIT ONLY ٢٠٢٦'
        result = probe.inspect_foundation(value, False, {'UNIT': 'ONLY'})
        self.assertTrue(result['effective_gregorian_with_consistent_years'])
        self.assertFalse(result['exact_ar_ar_SA'])
        self.assertEqual(result['actual_locale'], 'ar_SA@calendar=gregorian')

    def test_calendar_identifier_alone_does_not_prove_month_year_consistency(self):
        value = self.value()
        value['currentCalendar'] = value['autoupdatingCalendar'] = 'gregorian'
        for row in value['rows']:
            row['formatterCalendar'] = 'gregorian'
        result = probe.inspect_foundation(value, False, {'UNIT': 'ONLY'})
        self.assertFalse(result['effective_gregorian_with_consistent_years'])

    def test_bad_foundation_wire_shapes_fail(self):
        original = self.value()
        for key, bad in [('schema', True), ('rows', {}), ('currentCalendar', ''), ('preferredLanguages', []),
                         ('arguments', original['arguments'] + ['-AppleLocale', 'ar_SA'])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                probe.inspect_foundation({**original, key: bad}, False, {'UNIT': 'ONLY'})
        for key, bad in [('sectionYear', True), ('actualMonthTextTitle', ''), ('formatterCalendar', '')]:
            changed = deepcopy(original); changed['rows'][0][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                probe.inspect_foundation(changed, False, {'UNIT': 'ONLY'})

    def test_selection_receipt_must_match_actual_ax_and_setting(self):
        for key, bad in [('schema', True), ('label', 'Gregorian'), ('identifier', 'CALENDAR_DIRECTIONALITY_RIGHT_TO_LEFT_CELL_ID'),
                         ('selectedAfter', 1), ('hittable', False), ('didTap', False), ('tapStarted', 106),
                         ('settingsArguments', ['-AppleLocale', 'ar_SA']), ('settingsEnvironmentIsEmpty', False)]:
            changed = {**self.selection(), key: bad}
            with self.subTest(key=key), self.assertRaises(ValueError):
                probe.inspect_selection(changed, 'after-selection', self.ax(), self.header())
        with self.assertRaisesRegex(ValueError, 'AX Cell selection'):
            probe.inspect_selection(self.selection(True), 'after-selection', self.ax(), self.header())
        with self.assertRaisesRegex(ValueError, 'AX Cell selection'):
            duplicate = self.ax().split(b'Path to element:', 1)[0] * 2
            probe.inspect_selection(self.selection(), 'after-selection', duplicate, self.header())

    def test_reboot_observation_forbids_another_setting_input(self):
        value = self.selection(True, 'after-reboot')
        self.assertTrue(probe.inspect_selection(value, 'after-reboot', self.ax(True), self.header())['observed_selection'])
        for key, bad in [('didTap', True), ('tapStarted', 100), ('selectedBefore', False)]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'Reboot readback'):
                probe.inspect_selection({**value, key: bad}, 'after-reboot', self.ax(True), self.header())

    def test_unseen_cell_and_wrong_native_png_geometry_rejected(self):
        for frame in [{'x': 20, 'y': 850, 'width': 362, 'height': 55},
                      {'x': 20, 'y': 171, 'width': 0, 'height': 55},
                      {'x': float('nan'), 'y': 171, 'width': 362, 'height': 55}]:
            with self.assertRaises(ValueError):
                probe.inspect_selection({**self.selection(), 'frame': frame}, 'after-selection', self.ax(), self.header())
        for png in [b'', self.header().replace(struct.pack('>I', 1206), struct.pack('>I', 1207))]:
            with self.assertRaises(ValueError):
                probe.inspect_selection(self.selection(), 'after-selection', self.ax(), png)

    def test_actual_summary_requires_one_test_and_exact_simulator(self):
        value = {'result': 'Passed', 'totalTestCount': 1, 'passedTests': 1, 'failedTests': 0,
                 'skippedTests': 0, 'expectedFailures': 0,
                 'devicesAndConfigurations': [{'device': {'deviceId': 'UNIT', 'platform': 'iOS Simulator'}}]}
        self.assertEqual(probe.inspect_summary(value, 'UNIT')['passedTests'], 1)
        for key, bad in [('passedTests', True), ('totalTestCount', 2), ('skippedTests', 1), ('failedTests', 1),
                         ('devicesAndConfigurations', []), ('result', 'Failed')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                probe.inspect_summary({**value, key: bad}, 'UNIT')
        with self.assertRaises(ValueError):
            probe.inspect_summary(value, 'OTHER')

    def test_aggregate_never_hides_locale_change_behind_selected_gregorian(self):
        # SYNTHETIC aggregate control, not an observed user setting or real pass.
        phases = [{'phase': name, 'native_tests': {'totalTestCount': 1, 'passedTests': 1, 'failedTests': 0,
                    'skippedTests': 0, 'expectedFailures': 0}, 'globals': {'exact_ar_ar_SA': True},
                   'foundation': {mode: {'exact_ar_ar_SA': True, 'effective_gregorian_with_consistent_years': True}
                       for mode in ['no-override', 'capture-arguments']},
                   'selection': {'observed_selection': True}} for name, _ in probe.PHASES]
        self.assertTrue(probe.exact_workaround(phases))
        for index in [1, 2]:
            for gate in ['global', 'locale', 'effective', 'selected']:
                changed = deepcopy(phases)
                if gate == 'global': changed[index]['globals']['exact_ar_ar_SA'] = False
                if gate == 'locale': changed[index]['foundation']['no-override']['exact_ar_ar_SA'] = False
                if gate == 'effective': changed[index]['foundation']['capture-arguments']['effective_gregorian_with_consistent_years'] = False
                if gate == 'selected': changed[index]['selection']['observed_selection'] = False
                with self.subTest(index=index, gate=gate): self.assertFalse(probe.exact_workaround(changed))
        changed = deepcopy(phases); changed[2]['foundation'].pop('no-override')
        with self.assertRaisesRegex(ValueError, 'Exact observed modes'): probe.exact_workaround(changed)
        changed = deepcopy(phases); changed[2]['native_tests']['skippedTests'] = 1
        with self.assertRaisesRegex(ValueError, 'actual native test'): probe.exact_workaround(changed)

    def test_failed_native_phase_harvests_before_success_gates(self):
        scratch = Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH', os.environ.get('TMPDIR', tempfile.gettempdir())))
        scratch.mkdir(parents=True, exist_ok=True)
        for timeout in [False, True]:
            with tempfile.TemporaryDirectory(dir=scratch, prefix='calendar-failure-UNIT-') as temp:
                output = Path(temp)
                events = []
                def command(*args, **kwargs):
                    if args[0] == 'xcodebuild':
                        events.append('native')
                        if timeout: raise subprocess.TimeoutExpired(['UNIT_ONLY'], 1)
                        (output / 'after-selection/calendar-ui.xcresult').mkdir()
                        return SimpleNamespace(returncode=1)
                    if 'summary' in args:
                        events.append('summary')
                        return SimpleNamespace(returncode=0, stdout=json.dumps({'result': 'Failed'}))
                    events.append('export')
                    return SimpleNamespace(returncode=0, stdout='')
                def harvest(udid, folder):
                    events.append('raw-harvest')
                    value = {'status': 'UNIT RAW ONLY', 'documents_current_phase': 'UNPROVED'}
                    probe.base.save(folder / 'raw-harvest.json', value)
                    (folder / 'foundation-no-override.json').write_bytes(b'UNIT RAW ONLY NOT NATIVE')
                    return value
                with patch.object(probe.base, 'command', side_effect=command), patch.object(probe, 'harvest_raw', side_effect=harvest):
                    with self.assertRaises((ValueError, subprocess.TimeoutExpired)):
                        probe.phase('UNIT', 'UNIT', output, {}, 'after-selection', probe.PHASES[1][1])
                self.assertEqual(events[:2], ['native', 'raw-harvest'])
                if not timeout: self.assertGreater(events.index('summary'), events.index('raw-harvest'))
                record = probe.load(output / 'after-selection/phase-error.json')
                self.assertEqual(record['status'], 'FAIL')
                self.assertEqual(record['documents_current_phase'], 'UNPROVED')
                self.assertFalse(record['capture_use_authorized'])
                self.assertIsNotNone(record['raw_harvest_sha256'])
                self.assertFalse((output / 'after-selection/phase.json').exists())
                self.assertEqual((output / 'after-selection/foundation-no-override.json').read_bytes(), b'UNIT RAW ONLY NOT NATIVE')

    def test_partial_harvest_retains_other_documents_without_claiming_current_phase(self):
        scratch = Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH', os.environ.get('TMPDIR', tempfile.gettempdir())))
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch, prefix='calendar-partial-UNIT-') as temp:
            root = Path(temp); source = root / 'source/Documents'; source.mkdir(parents=True)
            (source / 'foundation-no-override.json').write_bytes(b'UNIT RAW ONLY NOT NATIVE')
            destination = root / 'destination'; destination.mkdir()
            with patch.object(probe, 'globals_', side_effect=ValueError('UNIT globals unavailable')), patch.object(
                    probe.base, 'command', return_value=SimpleNamespace(returncode=0, stdout=str(source.parent))):
                result = probe.harvest_raw('UNIT', destination)
            self.assertEqual(len(result['documents']), 1)
            self.assertEqual(result['documents'][0]['current_phase_binding'], 'NOT RUN')
            self.assertEqual({r['stage'] for r in result['errors']}, {'raw-globals', 'raw-document'})
            self.assertEqual(probe.load(destination / 'raw-harvest.json'), result)
            self.assertEqual((destination / 'foundation-no-override.json').read_bytes(), b'UNIT RAW ONLY NOT NATIVE')

    def test_workflow_and_ui_have_only_observed_isolated_scope(self):
        root = probe.base.ROOT
        workflow = yaml.load((root / '.github/workflows/app-store-refresh.yml').read_text(encoding='utf-8'), Loader=yaml.BaseLoader)
        self.assertEqual(set(workflow['on']), {'workflow_dispatch', 'workflow_call'})
        job = workflow['jobs']['calendar-probe']
        self.assertEqual(job['if'], "inputs.locales == 'calendar-probe'")
        self.assertEqual(job['needs'], 'calendar-probe-guard')
        self.assertEqual(job['permissions'], {'contents': 'read'})
        self.assertNotIn('secrets.', str(job))
        self.assertIn('run_calendar_user_selection_probe.py', str(job))
        self.assertEqual(job['steps'][-1]['if'], 'always()')
        ui = (probe.base.HERE / 'CalendarUserSelectionUITests.swift').read_text(encoding='utf-8')
        self.assertNotIn('settings.launchArguments =', ui)
        self.assertNotIn('settings.launchEnvironment =', ui)
        self.assertNotIn('CALENDAR_DIRECTIONALITY_', ui)
        self.assertIn('guard settings.launchArguments.isEmpty && settings.launchEnvironment.isEmpty else', ui)
        self.assertIn('guard settings.wait(for: .runningForeground', ui)
        self.assertIn('cells.element.label == "الميلادي", ready(cells.element) else', ui)
        self.assertIn('guard ready(nextElement) else', ui)
        self.assertIn('let target = try gregorian(settings, phase: "before-one-user-tap")', ui)
        select = ui.split('func test01SelectGregorianAndObserve()', 1)[1].split('func test02', 1)[0]
        self.assertEqual(select.count('target.tap()'), 1)
        reboot = ui.split('func test02ObserveAfterRebootWithoutSelectionInput()', 1)[1]
        self.assertNotIn('.tap()', reboot)
        self.assertNotIn('PhotoKit', ui)


if __name__ == '__main__':
    unittest.main(verbosity=2)
