#!/usr/bin/env python3
"""Source-only RTL navigation controls. Never grants native/visual approval."""
from pathlib import Path
import os
import re
import subprocess
import unittest

import concept_a_locales as locales

ROOT = Path(__file__).resolve().parents[2]
SWIFT = ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift'
BASE = '8b43b7fa27944e2cc40192846fda2f83310126a4'
RTL = {'ar', 'he', 'ur'}
ROUTES = {
    'editor': ('private func editorTool(', 'private func waitForEditorPreview(', 2),
    'month-title': ('private func conceptALocalizedOpenMonth(', 'private func conceptALocalizedMonthGeometry(', 1),
    'month-scroll': ('private func conceptALocalizedMonthGeometry(', 'private func captureConceptALocalizedMonths(', 1),
}


def body(source, start, end):
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError('Actual QA helper coverage is missing or ambiguous')
    return source.split(start, 1)[1].split(end, 1)[0]


def validate(source):
    for name, (start, end, expected) in ROUTES.items():
        helper = body(source, start, end)
        matches = re.findall(r'\[([^\]\n]+)\]\.contains\(language\)', helper)
        if len(matches) != expected:
            raise ValueError('Exact native navigation conditional coverage required: ' + name)
        for literal in matches:
            values = re.findall(r'"([a-z]+)"', literal)
            if len(values) != len(RTL) or set(values) != RTL:
                raise ValueError('Normal RTL navigation must include ar/he/ur only: ' + name)
        if 'language == "ar"' in helper:
            raise ValueError('Arabic-only native navigation is forbidden')
    return True


class RTLCaptureRoutes(unittest.TestCase):
    def test_actual_navigation_covers_all_three_rtl_languages(self):
        self.assertTrue(validate(SWIFT.read_text(encoding='utf-8')))
        for language, store in [('ar', 'ar-SA'), ('he', 'he'), ('ur', 'ur-PK')]:
            row = locales.resolve(store)
            self.assertEqual(row['language'], language)
            self.assertTrue(row['rtl'])

    def test_each_route_rejects_the_retained_arabic_only_source_shape(self):
        source = SWIFT.read_text(encoding='utf-8')
        for name, (start, end, _) in ROUTES.items():
            helper = body(source, start, end)
            mutation = helper.replace('["ar", "he", "ur"].contains(language)', 'language == "ar"')
            with self.subTest(route=name), self.assertRaises(ValueError):
                validate(source.replace(helper, mutation, 1))

    def test_each_route_rejects_missing_hebrew_or_urdu(self):
        source = SWIFT.read_text(encoding='utf-8')
        for name, (start, end, _) in ROUTES.items():
            helper = body(source, start, end)
            for wrong in ('["ar", "he"]', '["ar", "ur"]'):
                mutation = helper.replace('["ar", "he", "ur"]', wrong)
                with self.subTest(route=name, wrong=wrong), self.assertRaises(ValueError):
                    validate(source.replace(helper, mutation, 1))

    def test_route_rejects_extra_ltr_or_duplicated_language(self):
        source = SWIFT.read_text(encoding='utf-8')
        for wrong in ('["ar", "he", "ur", "ja"]', '["ar", "he", "ur", "ur"]'):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                validate(source.replace('["ar", "he", "ur"]', wrong))

    def test_physical_feed_and_all_other_xctest_bytes_are_preserved(self):
        baseline = subprocess.check_output(['git', 'show', BASE + ':PhotoMaidUITests/AppStoreCaptureTests.swift'],
                                           cwd=ROOT).decode('utf-8').replace('\r\n', '\n')
        current = SWIFT.read_text(encoding='utf-8')
        # Limit this regression's baseline comparison to the scope of this
        # navigation-only patch. Later intentional QA revisions must update the
        # binding instead of accidentally inheriting a native/visual PASS.
        self.assertEqual(baseline.count('language == "ar"'), 4)
        # The subsequent localized-only rail capture is intentional. Remove only
        # its exact additive helper and guarded call before the strict legacy
        # comparison; all feed/legacy source bytes remain protected.
        start = current.index('    /// Localized marketing capture only: ordinary rail scrolling, never product layout changes.\n')
        end = current.index('    private func captureConceptACreativeTools(', start)
        helper = current[start:end]
        self.assertIn('try conceptAV4Require(isConceptALocalized,', helper)
        current = current[:start] + current[end:]
        call = '''        if isConceptALocalized {
            try captureConceptALocalizedEditorRail(assetID: conceptAID("CA_30_pretty_08.jpg", in: initial))
        } else {
            snap("concept-a-editor")
        }'''
        self.assertEqual(current.count(call), 1)
        current = current.replace(call, '        snap("concept-a-editor")', 1)
        self.assertEqual(current, baseline.replace('language == "ar"', '["ar", "he", "ur"].contains(language)'))

    def test_actual_saved_month_title_alignment_source_check_only(self):
        retained = Path(os.environ.get('GALERIQ_CONCEPT_A_EVIDENCE_ROOT',
                            'F:/HermesOutput/GaleriQ/ConceptA-3b-50'))
        root = retained / 'run-47417724046/attempt-1/native-artifact'
        for language in ('ar', 'de', 'ja'):
            proof = __import__('json').loads((root / language / 'month-progress-proof.json').read_bytes())
            source = (root / language / 'screenshots/concept-a-v4-months.txt').read_text(encoding='utf-8')
            self.assertEqual(proof['status'], 'PASS')
            for row in proof['geometry']['rows']:
                # This is retained same-language AX, not newly approved pixels.
                self.assertIn(row['title'], source)
                self.assertEqual(row['menuAX']['elementType'], 9)
            width = proof['geometry']['screenAXFrame']['width']
            taps = [action['targetAX'] for action in proof['navigationActions']
                    if action['targetAX']['elementType'] == 48]
            self.assertEqual(len(taps), 2)
            for target in taps:
                frame = target['frame']
                midpoint = frame['x'] + frame['width'] / 2
                self.assertEqual(midpoint > width / 2, language in RTL)
                self.assertTrue(target['exists'] and target['hittable'])

    def test_editor_and_month_directions_stay_opposite_of_menu(self):
        source = SWIFT.read_text(encoding='utf-8')
        editor = body(source, ROUTES['editor'][0], ROUTES['editor'][1])
        self.assertIn('{ row.swipeRight() } else { row.swipeLeft() }', editor)
        self.assertIn('{ row.swipeLeft() } else { row.swipeRight() }', editor)
        title = body(source, ROUTES['month-title'][0], ROUTES['month-title'][1])
        self.assertIn('? text.frame.midX > controls.rowButton.frame.midX', title)
        self.assertIn(': text.frame.midX < controls.rowButton.frame.midX', title)
        scroll = body(source, ROUTES['month-scroll'][0], ROUTES['month-scroll'][1])
        self.assertIn('? 0.92 : 0.08, dy: 0.55', scroll)


if __name__ == '__main__':
    unittest.main()
