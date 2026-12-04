#!/usr/bin/env python3
"""Source/catalog controls for smoke06 onboarding; NOT Swift/XCTest execution.

The actual failed de run is retained outside the repository and replayed by
controller preflight. A fixed invocation count is never native completion.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import unittest

import concept_a_locales as locales

SWIFT = locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift'
TITLES = ('onb_story_title', 'onb_try_title', 'onb_safe_title',
          'onb_offer_title', 'onb_access_title')
REQUIRED = (
    'let expectedTitle = t(key)',
    'String(format: t("onb_progress")',
    'locale: Locale(identifier: appleLocale), arguments: [index + 1, titleKeys.count]',
    'app.staticTexts[expectedTitle].firstMatch',
    'NSPredicate(format: "label == %@", expectedProgress)',
    'title.exists && progress.exists && next.exists && next.isEnabled && next.isHittable',
    '[frame.minX, frame.minY, frame.maxX, frame.maxY].allSatisfy { $0.isFinite }',
    'app.windows.firstMatch.frame.contains(frame)',
    'previousFrame == frame',
    'ProcessInfo.processInfo.systemUptime - stableSince >= 0.5',
    'ready && title.exists && progress.exists && next.isHittable',
    'next.isEnabled && next.frame == previousFrame',
    'localized-onboarding-before-%02d',
    'app.debugDescription.write',
    'XCUIScreen.main.screenshot().pngRepresentation.write',
    '"actualTitle": title.label',
    '"actualProgress": progress.label',
    '"inputRequestedAt": Date().timeIntervalSince1970',
    '"status": "PENDING_TODAY_READBACK"',
    'next.tap()',
)


def validate_source(source):
    """Fail-closed source policy, not an emulator or a model of native success."""
    body = source.split('    func test09ConceptALocalizedStoreScreenshots() throws {', 1)[1].split(
        '    /// Select ONLY this test in the V4 workflow;', 1)[0]
    if 'for _ in 0..<5 { tap(e("onboarding.next")) }' in body:
        raise ValueError('blind tap-count navigation')
    helper = body.split('func completeLocalizedOnboarding() throws {', 1)[1].split(
        'func waitForLocalizedPhotoAccess() throws {', 1)[0]
    keys = tuple(re.findall(r'"(onb_[a-z_]+_title)"', helper))
    if keys != TITLES:
        raise ValueError('actual product page sequence differs')
    for token in REQUIRED:
        if token not in helper:
            raise ValueError('missing page/input readiness guard: ' + token)
    if helper.count('next.tap()') != 1 or 'tap(e("onboarding.next"))' in helper:
        raise ValueError('one guarded real input per page only')
    if not helper.index('conceptAV4Require(ready') < helper.index('next.tap()'):
        raise ValueError('input preceded actual readiness')
    run = body.split('            try conceptALocalizedReduceTransparency()', 1)[1]
    expected = ('launch("introduction")', 'try completeLocalizedOnboarding()',
                'try waitForLocalizedPhotoAccess()', 'launch("concept-a-library")')
    positions = [run.index(token) for token in expected]
    if positions != sorted(positions) or any(run.count(token) != 1 for token in expected):
        raise ValueError('onboarding/permission/library ordering differs')
    permission = body.split('func waitForLocalizedPhotoAccess() throws {', 1)[1].split(
        '// Localized lane only:', 1)[0]
    for token in ('e("today.quick.photos").exists && e("today.quick.photos").isHittable',
                  '!app.buttons["onboarding.next"].exists',
                  'localizedOnboardingSteps.count == 5',
                  '"status": "TODAY_READBACK_COMPLETE"',
                  '"actualTodayIdentifier": e("today.quick.photos").identifier',
                  'let labels = fullAccessLabels[language] ?? []',
                  'candidates.count == 1', 'labels.contains(actualLabel)'):
        if token not in permission:
            raise ValueError('missing actual Today/permission readback guard: ' + token)
    return True


class OnboardingSourceRegressions(unittest.TestCase):
    def test_actual_source_contract(self):
        self.assertTrue(validate_source(SWIFT.read_text(encoding='utf-8')))

    def test_old_five_generic_invocations_cannot_pass(self):
        source = SWIFT.read_text(encoding='utf-8').replace(
            'try completeLocalizedOnboarding()', 'for _ in 0..<5 { tap(e("onboarding.next")) }')
        with self.assertRaisesRegex(ValueError, 'blind tap-count'):
            validate_source(source)

    def test_removing_each_page_readiness_guard_is_rejected(self):
        original = SWIFT.read_text(encoding='utf-8')
        for token in REQUIRED:
            with self.subTest(removed=token):
                with self.assertRaises((ValueError, IndexError)):
                    validate_source(original.replace(token, 'REMOVED_SOURCE_CONTROL'))

    def test_missing_transition_or_final_readback_is_rejected(self):
        original = SWIFT.read_text(encoding='utf-8')
        for old in ('try waitForLocalizedPhotoAccess()',
                    '!app.buttons["onboarding.next"].exists',
                    'e("today.quick.photos").isHittable',
                    'localizedOnboardingSteps.count == 5',
                    '"status": "TODAY_READBACK_COMPLETE"'):
            with self.subTest(removed=old):
                with self.assertRaises((ValueError, IndexError)):
                    validate_source(original.replace(old, 'REMOVED_SOURCE_CONTROL'))

    def test_all_45_shipped_languages_have_exact_onboarding_keys(self):
        catalog = json.loads((locales.ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
        languages = {row['language'] for row in locales.LOCALES.values()}
        self.assertEqual(len(languages), 45)
        for language in sorted(languages):
            titles = []
            for key in (*TITLES, 'onb_progress', 'onb_next'):
                with self.subTest(language=language, key=key):
                    unit = catalog[key]['localizations'][language]['stringUnit']
                    self.assertEqual(unit['state'], 'translated')
                    text = unit['value']
                    self.assertTrue(text.strip())
                    if key in TITLES:
                        titles.append(text)
                    if key == 'onb_progress':
                        slots = re.findall(r'%(\d+)\$(?:ll)?d', text)
                        self.assertCountEqual(slots, ['1', '2'])
            self.assertEqual(len(titles), len(set(titles)))


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    print(json.dumps({'status': 'PASS' if result.wasSuccessful() else 'FAIL',
                      'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
                      'skipped': len(result.skipped), 'swift_compile': 'NOT RUN', 'native_capture': 'NOT RUN'}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
