#!/usr/bin/env python3
"""Offline contract tests. Fake data must NEVER be accepted as native evidence."""
from __future__ import annotations

import json
import inspect
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import concept_a_locales as locales
import collect_concept_a_l10n_provenance as collector
import run_concept_a_l10n_shard as runner
import create_capture_simulator as simulator


class LocaleContracts(unittest.TestCase):
    def test_exact_store_and_native_counts(self):
        self.assertEqual(locales.validate()['store_locales'], 50)
        jobs = locales.plan('all')['include']
        self.assertEqual(len(jobs), 8)
        self.assertEqual([len(job['captures']) for job in jobs], [6, 6, 6, 6, 6, 5, 5, 5])
        captures = [capture for job in jobs for capture in job['captures']]
        self.assertEqual(len(captures), 45)
        self.assertEqual(sum(len(capture['store_locales']) for capture in captures), 50)
        self.assertEqual(len({store for capture in captures for store in capture['store_locales']}), 50)
        self.assertEqual(len({capture['language'] for capture in captures}), 45)
        self.assertEqual(len({capture['store_locale'] for capture in captures}), 45)

    def test_smoke_and_rejected_lists(self):
        jobs = locales.plan('de-DE,ar-SA,ja')['include']
        self.assertEqual(len(jobs), 1)
        self.assertEqual([c['store_locale'] for c in jobs[0]['captures']], ['de-DE', 'ar-SA', 'ja'])
        for bad in ('en', 'EN-US', 'de-DE,ar-SA,', 'de-DE,de-DE', '', ' en-US', 'all,de-DE'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                locales.plan(bad)

    def test_alias_regions_and_portuguese_locale(self):
        captures = [c for shard in locales.plan('all')['include'] for c in shard['captures']]
        english = next(c for c in captures if c['language'] == 'en')
        self.assertEqual(english['apple_locale'], 'en_US')
        self.assertEqual(english['store_locales'], ['en-AU', 'en-CA', 'en-GB', 'en-US'])
        self.assertEqual(locales.resolve('en-AU')['apple_locale'], 'en_AU')
        self.assertEqual(locales.resolve('fr-CA')['apple_locale'], 'fr_CA')
        self.assertEqual(locales.resolve('pt-PT')['apple_locale'], 'pt_PT')
        self.assertEqual(locales.resolve('pt-BR')['apple_locale'], 'pt_BR')
        self.assertEqual(locales.resolve('zh-Hant')['apple_locale'], 'zh_Hant_TW')
        self.assertEqual([s for s in locales.LOCALES if locales.resolve(s)['rtl']], ['ar-SA', 'he', 'ur-PK'])
        self.assertEqual(locales.primary_apple_language('(\n    "zh-Hant",\n    en\n)\n'), 'zh-Hant')
        self.assertEqual(locales.primary_apple_language('(\n    de,\n    en\n)\n'), 'de')
        for bad in ('de', '()', '(\n  de,, en\n)', '("de"; "en")'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                locales.primary_apple_language(bad)

    def test_native_test_source_protects_release_ui(self):
        test = (locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
        self.assertIn('func test09ConceptALocalizedStoreScreenshots()', test)
        self.assertNotIn('rtl ? "right" : "left"', test)
        self.assertIn('swipeFeed("left")', test)
        self.assertIn('STORE_CAPTURE_APPLE_LOCALE', test)
        self.assertIn('localized-system-dialog.json', test)
        for name in ['PhotoMaid/App/StoreCapture.swift', 'PhotoMaid/Features/Feed/FeedViewModel.swift',
                     'PhotoMaid/Features/Editor/EditorModel.swift', 'PhotoMaid/Features/Studio/CollageView.swift',
                     'PhotoMaid/Features/Feed/SeriesCompareView.swift']:
            text = (locales.ROOT / name).read_text(encoding='utf-8')
            self.assertIn('#if QA_FIXTURES && targetEnvironment(simulator)', text, name)

    def test_workflow_is_manual_and_bounded(self):
        import yaml
        data = yaml.safe_load((locales.ROOT / '.github/workflows/app-store-refresh.yml').read_text(encoding='utf-8'))
        triggers = data.get('on', data.get(True))
        self.assertEqual(set(triggers), {'workflow_dispatch', 'workflow_call'})
        self.assertEqual(set(triggers['workflow_call']['inputs']), {'locales', 'devices'})
        self.assertEqual(set(triggers['workflow_dispatch']['inputs']), {'locales', 'devices'})
        self.assertEqual(data['permissions'], {'contents': 'read'})
        self.assertEqual(data['jobs']['capture']['strategy']['max-parallel'], 2)
        self.assertEqual(data['jobs']['capture']['runs-on'], 'macos-26')
        self.assertNotIn('build', data['jobs'])
        self.assertEqual(data['jobs']['english-call']['if'], "inputs.locales == 'en'")
        self.assertEqual(data['jobs']['english-call']['needs'], 'call-guard')
        self.assertEqual(data['jobs']['plan']['if'], "inputs.locales != 'en' && inputs.locales != 'diagnostic' && inputs.locales != 'diagnostic-27' && inputs.locales != 'permission-resources' && inputs.locales != 'calendar-probe' && inputs.locales != 'permission-tcc-family' && inputs.locales != 'permission-resolution'")
        self.assertEqual(data['jobs']['call-guard']['if'], "inputs.locales == 'en'")
        self.assertEqual(data['jobs']['call-guard']['runs-on'], 'ubuntu-24.04')
        self.assertIn('Unsupported workflow_call', str(data['jobs']['call-guard']['steps']))
        guard = str(data['jobs']['english-call']['steps'])
        self.assertIn('Unsupported workflow_call', guard)
        self.assertIn('REQUESTED_DEVICES', guard)
        planner = str(data['jobs']['plan']['steps'])
        self.assertIn('matrix=$(python3 scripts/store/concept_a_locales.py plan', planner)
        self.assertNotIn('echo "matrix=$(python3', planner)
        self.assertNotIn('REQUESTED_LOCALES', planner)
        text = (locales.ROOT / '.github/workflows/app-store-refresh.yml').read_text(encoding='utf-8')
        self.assertIn('authorized external one-shot watchdog', text)
        self.assertIn('retry_unacquired_l10n_run.py', text)
        self.assertNotIn("github.event_name == 'workflow_call'", text)
        self.assertIn('exact-attempt API/jobs', text)
        self.assertIn('test08ConceptAV4StoreScreenshots',
                      (locales.ROOT / 'scripts/store/capture.sh').read_text(encoding='utf-8'))
        self.assertIn('run_concept_a_l10n_shard.py', str(data['jobs']['capture']['steps']))
        self.assertEqual(data['jobs']['capture']['env']['CAPTURE_IOS_RUNTIME'], '26.4')
        self.assertIn("os.environ['CAPTURE_IOS_RUNTIME']", inspect.getsource(runner.main))
        self.assertIn("'--ios-runtime', ios_runtime", inspect.getsource(runner.main))
        self.assertIn("device.get('runtime_requested') == requested", inspect.getsource(collector.collect))
        self.assertIn("run('xcrun', 'simctl', 'erase', udid", inspect.getsource(runner.capture))
        self.assertIn("run('xcrun', 'simctl', 'delete', udid", inspect.getsource(runner.main))

    def test_real_iphone_runtime_selection_is_exact_and_fails_closed(self):
        rows = [
            {'isAvailable': True, 'name': 'iOS 26.2', 'version': '26.2',
             'identifier': 'com.apple.CoreSimulator.SimRuntime.iOS-26-2'},
            {'isAvailable': True, 'name': 'iOS 26.4', 'version': '26.4.1',
             'identifier': 'com.apple.CoreSimulator.SimRuntime.iOS-26-4'},
            {'isAvailable': False, 'name': 'iOS 26.5', 'version': '26.5',
             'identifier': 'com.apple.CoreSimulator.SimRuntime.iOS-26-5'},
        ]
        self.assertEqual(simulator.select_iphone_runtime(rows, '26.4')['version'], '26.4.1')
        self.assertEqual(simulator.select_iphone_runtime(rows, '26.2')['version'], '26.2')
        for candidate in ('26.3', '26.5', '26.4.1', '27.1'):
            with self.subTest(candidate=candidate), self.assertRaisesRegex(ValueError, 'BLOCKED'):
                simulator.select_iphone_runtime(rows, candidate)
        for wrong in (rows[:1], [{**rows[1], 'identifier': rows[0]['identifier']}],
                      [{**rows[1], 'version': '26.5'}], [{**rows[1], 'isAvailable': False}],
                      rows[1:2] * 2):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, 'BLOCKED'):
                simulator.select_iphone_runtime(wrong, '26.4')


class ProvenanceNegativeControls(unittest.TestCase):
    def setUp(self):
        scratch = Path('C:/Users/user/AppData/Local/hermes/cache/scratch')
        scratch.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix='galeriq-l10n-contract-', dir=scratch)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.row = locales.resolve('ar-SA')
        (self.root / 'fixture-manifest.json').write_text('{}', encoding='utf-8')
        (self.root / 'locale-map.json').write_text(json.dumps(self.row), encoding='utf-8')

    def test_wrong_alias_or_wrong_branch_is_not_a_capture(self):
        (self.root / 'store-locale-binding.json').write_text(json.dumps({
            'schema': 1, 'store_locales': ['en-US'], 'native_capture_store_locale': 'ar-SA',
            'requested_store_regions': {'en-US': 'US'}, 'native_capture_region': 'SA',
            'native_capture_apple_locale': 'ar_SA',
            'copy_status': 'NOT RUN; separate Store-locale marketing copy'}), encoding='utf-8')
        with patch.dict(os.environ, {'GITHUB_REF_NAME': collector.BRANCH, 'GITHUB_SHA': 'a'*40,
                                  'GITHUB_EVENT_NAME': 'workflow_dispatch', 'CAPTURE_MODE': 'concept-a-l10n',
                                  'GITHUB_RUN_ID': '1', 'GITHUB_RUN_ATTEMPT': '1',
                                  'GITHUB_REPOSITORY': 'example/example',
                                  'CAPTURE_STORE_LOCALE': 'ar-SA', 'CAPTURE_LOCALE': 'ar',
                                  'CAPTURE_APPLE_LOCALE': 'ar_SA'}):
            with self.assertRaisesRegex(ValueError, 'Region-sharing'):
                collector.validate_pins(self.root, self.row)
            (self.root / 'store-locale-binding.json').write_text(json.dumps({
                'schema': 1, 'store_locales': ['ar-SA'], 'native_capture_store_locale': 'ar-SA',
                'requested_store_regions': {'ar-SA': 'SA'}, 'native_capture_region': 'SA',
                'native_capture_apple_locale': 'ar_SA',
                'copy_status': 'NOT RUN; separate Store-locale marketing copy'}), encoding='utf-8')
            self.assertEqual(collector.validate_pins(self.root, self.row)['store_locales'], ['ar-SA'])
            with patch.dict(os.environ, {'GITHUB_REF_NAME': 'release'}):
                with self.assertRaisesRegex(ValueError, 'branch'):
                    collector.validate_pins(self.root, self.row)
            with patch.dict(os.environ, {'GITHUB_RUN_ATTEMPT': '01'}):
                with self.assertRaisesRegex(ValueError, 'canonical positive'):
                    collector.validate_pins(self.root, self.row)

    def test_native_settings_cannot_pass_from_a_declared_switch_value_alone(self):
        with self.assertRaises((ValueError, FileNotFoundError)):
            collector.validate_settings(self.root, self.row)
        (self.root / 'concept-a-system-settings.json').write_text(json.dumps({
            'schema': 1, 'status': 'PASS', 'nativeReadbackStatus': 'PASS',
            'actualSwitchValue': '1', 'publicAppCheckpoint': 'l10n-initial-library',
            'publicAppEvidenceFile': 'concept-a-evidence.json',
            'publicAppReduceTransparency': True, 'publicAppLocale': self.row['apple_locale'],
            'language': self.row['language'],
            'storeLocale': self.row['store_locale'], 'appleLocale': self.row['apple_locale'],
            'preferencesLaunchArguments': ['-AppleLanguages', '(' + self.row['language'] + ')', '-AppleLocale', self.row['apple_locale']],
            'actualNavigationIdentifiers': ['com.apple.settings.accessibility', 'DISPLAY_AND_TEXT'],
            'actualSwitchIdentifier': 'REDUCE_TRANSPARENCY',
            'path': ['Accessibility', 'Display & Text Size', 'Reduce Transparency'],
            'method': 'real native Settings UI leaf control with bounded observed-OFF retries, not private defaults',
            'actualNavigationLabels': ['Accessibility', 'Display & Text Size'],
            'actualSwitchLabel': 'Reduce Transparency',
            'actualSwitchFrame': {'x': 100, 'y': 100, 'width': 50, 'height': 20},
            'beforeSwitchValue': '1', 'toggleTapAttempts': []}), encoding='utf-8')
        with self.assertRaises((ValueError, FileNotFoundError)):
            collector.validate_settings(self.root, self.row)

    def test_missing_native_xctest_is_not_a_pass(self):
        with self.assertRaises((ValueError, FileNotFoundError)):
            collector.validate_test(self.root)

    def test_fixture_records_must_be_real_files(self):
        records = [{'file': f'CA_{i:02}.jpg'} for i in range(37)]
        folder = self.root / 'fixture'
        folder.mkdir()
        (folder / 'fixture-manifest.json').write_text(json.dumps({
            'status': 'PASS', 'images': 35, 'videos': 2, 'records': records}), encoding='utf-8')
        with self.assertRaises(ValueError):
            runner.fixture_rows(folder)
        # Structural negative: filenames alone cannot authenticate downloaded media.
        for record in records:
            (folder / record['file']).write_bytes(b'x')
            record.update({'bytes': 1, 'sha256': 'a' * 64})
        (folder / 'fixture-manifest.json').write_text(json.dumps({
            'status': 'PASS', 'images': 35, 'videos': 2, 'records': records}), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'resource bytes differ'):
            runner.fixture_rows(folder)

    def test_approved_twelve_sources_are_closed_named_set(self):
        approved = collector.approved_sources()
        self.assertEqual(len(collector.SCREENS), 12)
        self.assertEqual(len(set(collector.SCREENS)), 12)
        self.assertEqual(len(collector.KEYS), 12)
        self.assertEqual(set(approved['sources']), set(collector.SCREENS))
        self.assertIn('concept-a-vault', approved['sources'])
        self.assertIn('concept-a-later', approved['sources'])
        self.assertIn('concept-a-v4-months', approved['sources'])
        self.assertIn('concept-a-v4-smart-review', approved['sources'])
        self.assertNotIn('concept-a-vault-locked', approved['sources'])
        self.assertNotIn('concept-a-later-list', approved['sources'])
        self.assertIn("'source_pixels_sha256'", inspect.getsource(collector.collect))
        self.assertIn("screenshots/concept-a-l10n-swipe.png", inspect.getsource(collector.validate_screens))
        design = json.loads((locales.ROOT / 'app-store/concepts/A/r5-copy-en.json').read_text(encoding='utf-8'))
        design['slots'][1]['details'][0]['source'] = 'concept-a-vault-locked.png'
        master = self.root / 'app-store/concepts/A/r5-copy-en.json'
        master.parent.mkdir(parents=True)
        master.write_text(json.dumps(design), encoding='utf-8')
        with patch.object(locales, 'ROOT', self.root), self.assertRaisesRegex(ValueError, 'source set'):
            collector.approved_sources()
        # Labelled structural negative control, not a purported native capture:
        # a savedAnchor that simply copies the expected text cannot count as AX.
        catalog = json.loads((locales.ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
        anchors = [{'file': f'screenshots/{name}.png', 'key': key,
                    'localizedText': catalog.get(key, {}).get('localizations', {}).get('ar', {}).get('stringUnit', {}).get('value', 'formatted native quantity'),
                    'actualLabel': catalog.get(key, {}).get('localizations', {}).get('ar', {}).get('stringUnit', {}).get('value', 'formatted native quantity'),
                    'nativeAXFile': f'screenshots/{name}.txt'}
                   for name, key in zip(collector.three_b.screens('ar'),
                       ('basket_empty_media' if key == 'basket_confirm_media_action' else key for key in collector.KEYS))]
        (self.root / 'localized-ui-proof.json').write_text(json.dumps({
            'schema': 1, 'storeLocale': 'ar-SA', 'language': 'ar', 'appleLocale': 'ar_SA',
            'heldSwipeDirection': 'left', 'rtlIllustrativeGestureUndone': False,
            'nativeSources': [item['file'] for item in anchors], 'anchors': anchors}), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'observed AX role'):
            collector.validate_ui(self.root, self.row, [{'file': item['file']} for item in anchors])
        anchors[0]['actualRole'] = 'Button'
        (self.root / 'screenshots').mkdir()
        (self.root / 'screenshots/concept-a-swipe.txt').write_text(
            'Button, label: "context ' + anchors[0]['localizedText'] + '"\n', encoding='utf-8')
        (self.root / 'localized-ui-proof.json').write_text(json.dumps({
            'schema': 1, 'storeLocale': 'ar-SA', 'language': 'ar', 'appleLocale': 'ar_SA',
            'heldSwipeDirection': 'left', 'rtlIllustrativeGestureUndone': False,
            'nativeSources': [item['file'] for item in anchors], 'anchors': anchors}), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'complete observed label/value'):
            collector.validate_ui(self.root, self.row, [{'file': item['file']} for item in anchors])
        anchors[0]['actualValue'] = ''
        (self.root / 'screenshots/concept-a-swipe.txt').write_text(
            "Button, 0x1, {{10.0, 20.0}, {100.0, 30.0}}, label: '" + anchors[0]['localizedText'] + "'\n",
            encoding='utf-8')
        (self.root / 'localized-ui-proof.json').write_text(json.dumps({
            'schema': 1, 'storeLocale': 'ar-SA', 'language': 'ar', 'appleLocale': 'ar_SA',
            'heldSwipeDirection': 'left', 'rtlIllustrativeGestureUndone': False,
            'nativeSources': [item['file'] for item in anchors], 'anchors': anchors}), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'observed AX role'):
            collector.validate_ui(self.root, self.row, [{'file': item['file']} for item in anchors])
        with self.assertRaises((ValueError, FileNotFoundError)):
            collector.validate_states(self.root, self.row, [])
        self.assertEqual(collector.TEST, 'AppStoreCaptureTests/test09ConceptALocalizedStoreScreenshots')


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    print(json.dumps({'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
                      'status': 'PASS' if result.wasSuccessful() else 'FAIL', 'native_capture': 'NOT RUN'}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
