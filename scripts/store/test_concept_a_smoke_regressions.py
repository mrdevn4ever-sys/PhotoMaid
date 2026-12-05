#!/usr/bin/env python3
"""Offline regressions for the failed smoke; never promotes its native evidence.

Source assertions are NOT Swift compilation/XCTest. Synthetic polling controls
are explicitly labelled and are never written as a purported native capture.
Pass GALERIQ_SMOKE_EVIDENCE to also exercise immutable run/attempt diagnostics.
"""
from __future__ import annotations

import inspect
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

import collect_concept_a_l10n_provenance as collector
import concept_a_locales as locales

BASE = '1000717da3430e8f6c0df199060a907153c663af'
SWIFT = locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift'
START = '    func test09ConceptALocalizedStoreScreenshots() throws {'
END = '    /// Select ONLY this test in the V4 workflow; retain all legacy scenarios and helpers unchanged.'
EVIDENCE = os.environ.get('GALERIQ_SMOKE_EVIDENCE')


def test09_source():
    return SWIFT.read_text(encoding='utf-8').split(START, 1)[1].split(END, 1)[0]


def synthetic_state(**changes):
    """Labelled structural control, not native evidence."""
    return {'fixtureMode': False, 'setupErrors': [], 'readReady': True,
            'libraryLoaded': True, **changes}


class PollingRegressions(unittest.TestCase):
    def test_uses_final_poll_not_first(self):
        first = synthetic_state(duplicates={'running': True})
        final = synthetic_state(duplicates={'running': False, 'complete': True})
        log = [{'checkpoint': 'duplicate-scan-finished', 'state': first},
               {'checkpoint': 'duplicate-scan-finished', 'state': final}]
        self.assertIs(collector.observed_state(log, 'duplicate-scan-finished'), final)

    def test_does_not_scan_backwards_to_an_earlier_success(self):
        first = synthetic_state(duplicates={'complete': True, 'failed': False})
        final = synthetic_state(duplicates={'complete': False, 'failed': True})
        log = [{'checkpoint': 'scan', 'state': first}, {'checkpoint': 'scan', 'state': final}]
        self.assertIs(collector.observed_state(log, 'scan'), final)
        self.assertIs(collector.observed_state(log, 'scan')['duplicates']['complete'], False)

    def test_final_unready_or_synthetic_poll_cannot_fall_back(self):
        for changes in ({'readReady': False}, {'libraryLoaded': False},
                        {'fixtureMode': True}, {'setupErrors': ['labelled control']}):
            with self.subTest(changes=changes):
                log = [{'checkpoint': 'scan', 'state': synthetic_state()},
                       {'checkpoint': 'scan', 'state': synthetic_state(**changes)}]
                with self.assertRaisesRegex(ValueError, 'unready, synthetic, or has setup errors'):
                    collector.observed_state(log, 'scan')

    def test_missing_checkpoint_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Missing actual read-only checkpoint'):
            collector.observed_state([{'checkpoint': 'other', 'state': synthetic_state()}], 'scan')

    def test_library_and_settings_use_canonical_poll_selection(self):
        library = inspect.getsource(collector.validate_library)
        settings = inspect.getsource(collector.validate_settings)
        for name in ('l10n-initial-library',
                     'l10n-real-decisions', 'duplicate-scan-finished', 'large-files-measured',
                     'l10n-real-series', 'collage-four-originals-loaded'):
            self.assertIn("observed_state(observations, '" + name + "')", library)
        self.assertIn('validate_held_commit(', library)
        held = inspect.getsource(collector.validate_held_commit)
        self.assertIn('v4.checkpoint(observations, before_name)', held)
        self.assertIn('v4.checkpoint(observations, after_name)', held)
        self.assertIn('before_order < after_order', held)
        self.assertIn("observed_state(observations, proof['publicAppCheckpoint'])", settings)
        self.assertIn("scan.get('duplicates', {}).get('complete') is True", library)
        self.assertIn("scan['duplicates'].get('failed') is False", library)
        self.assertIn("len(scan['duplicates'].get('groups', [])) == 1", library)


class SwiftSourceContracts(unittest.TestCase):
    """Source-only gates; these do not execute the new Swift helper."""

    def test_all_other_capture_methods_and_legacy_permission_helper_are_unchanged(self):
        old = subprocess.check_output(['git', 'show', BASE + ':PhotoMaidUITests/AppStoreCaptureTests.swift'],
                                      cwd=locales.ROOT).decode('utf-8')
        current = SWIFT.read_text(encoding='utf-8')
        # Only the two inherited editor-rail predicates are expanded by the
        # owner-authorized ar/he/ur navigation patch; all other bytes stay bound.
        from test_concept_a_rtl_capture_routes import validate as validate_rtl_routes
        self.assertTrue(validate_rtl_routes(current))
        from test_concept_a_editor_rail import restore_legacy_editor_scope
        current = restore_legacy_editor_scope(current)
        self.assertEqual(old.count('language == "ar"'), 2)
        old = old.replace('language == "ar"', '["ar", "he", "ur"].contains(language)')
        # Exact bounded OCR-only addition to the existing localized branch.
        # Restore it for the legacy-body comparison; new tests verify its guard.
        from test_concept_a_3b_smoke04_regressions import restore_legacy_held_scope
        prefix = restore_legacy_held_scope(current).split(START, 1)[0]
        ocr_start = '                // Native DE frame shows Ändern, but Vision returned Andern.\n'
        ocr_end = '                visible = actualText.localizedCaseInsensitiveContains(expectedDate) && changeVisible\n'
        before, extra = prefix.split(ocr_start, 1)
        _, after = extra.split(ocr_end, 1)
        prefix = before + '                visible = actualText.localizedCaseInsensitiveContains(expectedDate) && actualText.localizedCaseInsensitiveContains(t("change"))\n' + after
        receipt_start = '                if isConceptALocalized {\n                    frames[index]["expectedDate"]'
        before, extra = prefix.split(receipt_start, 1)
        _, after = extra.split('                }\n', 1)
        prefix = before + after
        # Settings is intentionally localized now. Its exact new ID/locale/UI
        # readbacks are checked by smoke3 regressions; preserve every other byte.
        settings_start = '    /// Only test09 uses this'
        settings_end = '    /// Twelve *native* r5 source states'
        before, settings = prefix.split(settings_start, 1)
        _, after = settings.split(settings_end, 1)
        baseline_settings = old.split(settings_start, 1)[1].split(settings_end, 1)[0]
        prefix = before + settings_start + baseline_settings + settings_end + after
        self.assertEqual(old.split(START, 1)[0], prefix)
        self.assertEqual(old.split(END, 1)[1], current.split(END, 1)[1])
        original_support = subprocess.check_output(['git', 'show', BASE + ':PhotoMaidUITests/UITestSupport.swift'],
                                                  cwd=locales.ROOT).decode('utf-8')
        self.assertEqual(original_support,
                         (locales.ROOT / 'PhotoMaidUITests/UITestSupport.swift').read_text(encoding='utf-8'))

    def test_saved_anchor_matches_actual_fields_not_identifier(self):
        body = test09_source().split('        func savedAnchor(', 1)[1].split('        func waitForLocalizedPhotoAccess()', 1)[0]
        self.assertNotIn('line.contains(text)', body)
        self.assertIn('observedAXAttribute("label", in: line) ?? ""', body)
        self.assertIn('observedAXAttribute("value", in: line) ?? ""', body)
        self.assertIn('return actualLabel.contains(text) || actualValue.contains(text)', body)
        self.assertIn('"nativeAXFile": "screenshots/\\(name).txt"', body)

    def test_only_verified_smoke_permission_labels_and_fail_closed_unknowns(self):
        source = test09_source()
        body = source.split('        func waitForLocalizedPhotoAccess() throws {', 1)[1].split('        do {', 1)[0]
        self.assertIn('"ar": ["السماح بالوصول الكامل"]', body)
        self.assertIn('"ja": ["フルアクセスを許可"]', body)
        self.assertIn('let labels = fullAccessLabels[language] ?? []', body)
        self.assertIn('candidates.count == 1', body)
        self.assertIn('labels.contains(actualLabel)', body)
        self.assertIn('if tappedLabel == nil && !labels.isEmpty', body)
        self.assertIn('try preserve("before")', body)
        self.assertIn('try preserve("failure")', body)
        self.assertIn('e("today.quick.photos").exists', body)
        self.assertNotIn('element(boundBy:', body)
        self.assertNotIn('resolvePrivacyPrompts(', body)
        self.assertEqual(body.count('allow.tap()'), 1)
        self.assertIn('try waitForLocalizedPhotoAccess()', source)
        self.assertNotIn('\n            waitForPhotoAccess()', source)


@unittest.skipUnless(EVIDENCE, 'No immutable smoke artifact supplied; native NOT RUN regardless')
class RetainedSmokeDiagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(EVIDENCE)
        cls.de = cls.root / 'de'
        cls.observations = collector.v4.load_evidence(cls.de)

    def test_actual_final_duplicate_poll_is_complete(self):
        polls = [row['state'] for row in self.observations if row['checkpoint'] == 'duplicate-scan-finished']
        self.assertGreater(len(polls), 1)
        self.assertIs(polls[0]['duplicates']['running'], True)
        result = collector.observed_state(self.observations, 'duplicate-scan-finished')
        self.assertEqual(result, polls[-1])
        self.assertIs(result['duplicates']['complete'], True)
        self.assertIs(result['duplicates']['failed'], False)
        self.assertEqual(len(result['duplicates']['groups']), 1)

    def test_old_collector_reproduces_poll_bug_new_one_still_rejects_incomplete_run(self):
        original = subprocess.check_output(['git', 'show', BASE + ':scripts/store/collect_concept_a_l10n_provenance.py'],
                                           cwd=locales.ROOT).decode('utf-8')
        namespace = {'__file__': str(Path(collector.__file__)), '__name__': '_smoke_pre_repair_collector'}
        exec(compile(original, namespace['__file__'], 'exec'), namespace)
        fixture = collector.load(self.de, 'fixture-manifest.json')
        row = locales.resolve('de-DE')
        with self.assertRaisesRegex(ValueError, 'One real complete two-image duplicate scan required'):
            namespace['validate_library'](self.de, fixture, row)
        # The actual native test stopped before this scene. Do not fabricate it.
        with self.assertRaisesRegex(ValueError, 'Missing actual read-only checkpoint: concept-a-l10n-swipe-before-held'):
            collector.validate_library(self.de, fixture, row)
        with self.assertRaisesRegex(ValueError, 'Missing actual read-only checkpoint: l10n-real-series'):
            collector.observed_state(self.observations, 'l10n-real-series')

    def test_all_three_real_failed_xctests_remain_rejected(self):
        for language in ('de', 'ar', 'ja'):
            with self.subTest(language=language):
                root = self.root / language
                summary = collector.load(root, 'summary.json')
                self.assertEqual((summary['totalTestCount'], summary['passedTests'],
                                  summary['failedTests'], summary['skippedTests']), (1, 0, 1, 0))
                with self.assertRaisesRegex(ValueError, 'Exactly one genuine passing unskipped native test09 required'):
                    collector.validate_test(root)

    def test_actual_duplicate_ax_has_label_less_navigationbar_then_real_title(self):
        lines = (self.de / 'screenshots/concept-a-duplicates.txt').read_text(encoding='utf-8').splitlines()
        identifier = next(i for i, line in enumerate(lines) if "NavigationBar," in line and "identifier: 'Duplikate'" in line)
        title = next(i for i, line in enumerate(lines) if "StaticText," in line and "label: 'Duplikate'" in line)
        self.assertNotIn('label:', lines[identifier])
        self.assertGreater(title, identifier)
        self.assertRegex(lines[title], r'\{\{[0-9., ]+\}, \{[0-9., ]+\}\}')


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    print(json.dumps({'status': 'PASS' if result.wasSuccessful() else 'FAIL',
                      'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
                      'skipped': len(result.skipped), 'swift_compile': 'NOT RUN', 'native_capture': 'NOT RUN'}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
