#!/usr/bin/env python3
"""Smoke07 real timing replay and prospective source controls, not native PASS."""
import hashlib
import json
import os
from pathlib import Path
import re
import unittest

import collect_concept_a_l10n_provenance as collector
import concept_a_locales as locales

SWIFT = locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift'
EVIDENCE = Path(os.environ.get('GALERIQ_CONCEPT_A_EVIDENCE_ROOT', 'F:/HermesOutput/GaleriQ/ConceptA-3b-50'))
RAW = EVIDENCE / 'run-47390103027/attempt-2/native-artifact'


def validate_source(source):
    body = source.split('    func test09ConceptALocalizedStoreScreenshots() throws {', 1)[1].split(
        '    /// Select ONLY this test in the V4 workflow;', 1)[0]
    for direction, clock, variable, suffix in (
        ('left', 'heldAt', 'receipt', 'swipe'),
        ('right', 'laterHeldAt', 'laterReceipt', 'later-swipe')):
        start = body.index('let ' + clock + ' = Date().timeIntervalSince1970')
        name = 'concept-a-l10n-' + suffix
        call = re.search(r'try holdSwipe\("' + direction + r'", still: "' + name +
                         r'",\s*offset: CGVector\(dx: (-?\d+), dy: -20\), holdDuration: (\d+)', body)
        gate = re.search(r'\(' + variable + r'\["finished"\] as\? Double \?\? \.infinity\) < ' +
                         clock + r' \+ (\d+)', body)
        if not call or not gate or not start < call.start() < gate.start():
            raise ValueError('Missing ordered physical hold/conservative completion gate')
        hold, deadline = int(call[2]), int(gate[1])
        if hold != 60 or deadline != hold - 1:
            raise ValueError('Physical hold and conservative deadline must change together')
        if int(call[1]) != (-150 if direction == 'left' else 150):
            raise ValueError('Physical feed directions must never mirror for RTL')
        if '(' + variable + '["requested"] as? Double ?? 0) >= ' + clock not in body:
            raise ValueError('Acquisition may not precede the held input window')
    for token in ('captureAfterRelease: true', 'pillReceipt["actualDateAndChangeVisible"] as? Bool == true',
                  'pillReceipt["selectedFrameIndex"] as? Int != nil', 'feedPosition() == beforeLater + 1'):
        if token not in body:
            raise ValueError('Actual native post-release Later proof removed')
    return True


class Smoke07AcquisitionRegression(unittest.TestCase):
    def test_actual_source_physically_holds_longer_with_strict_paired_bound(self):
        self.assertTrue(validate_source(SWIFT.read_text(encoding='utf-8')))

    def test_mismatched_hold_bound_or_mirrored_feed_cannot_pass(self):
        source = SWIFT.read_text(encoding='utf-8')
        changes = [('holdDuration: 60', 'holdDuration: 25'),
                   ('< heldAt + 59', '< heldAt + 60'),
                   ('< laterHeldAt + 59', '< laterHeldAt + 120'),
                   ('(receipt["requested"] as? Double ?? 0) >= heldAt', 'true'),
                   ('(laterReceipt["requested"] as? Double ?? 0) >= laterHeldAt', 'true'),
                   ('offset: CGVector(dx: -150, dy: -20)', 'offset: CGVector(dx: 150, dy: -20)'),
                   ('pillReceipt["actualDateAndChangeVisible"] as? Bool == true', 'true'),
                   ('feedPosition() == beforeLater + 1', 'true')]
        for old, new in changes:
            self.assertIn(old, source)
            with self.subTest(mutation=old), self.assertRaises(ValueError):
                validate_source(source.replace(old, new))

    def test_actual_ja_35_second_simctl_exceeded_old_window_despite_warmup(self):
        root = RAW / 'ja'
        path = root / 'stills/concept-a-l10n-swipe.json'
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         'b4955a0a5659652d2fb4286ad357148ec5640be8c69737f3fd061cde4b051efd')
        receipt = json.loads(path.read_text(encoding='utf-8'))
        warmup = json.loads((root / 'stills/warmup-concept-a-l10n.json').read_text(encoding='utf-8'))
        elapsed = receipt['finished'] - receipt['requested']
        self.assertGreater(elapsed, 35)
        self.assertGreater(elapsed, 24)
        self.assertLess(warmup['finished'], receipt['requested'])
        # requested >= heldAt plus elapsed >24 makes finished <heldAt+24 impossible.
        # This replay deliberately does NOT invent an actual heldAt or certify a
        # longer future input. The old attempt remains failed and diagnostic.
        self.assertIn('then hold for 25.0 seconds', (root / 'tests.log').read_text(encoding='utf-8'))
        failure = json.loads((root / 'localized-failure.json').read_text(encoding='utf-8'))
        self.assertIn('Native swipe must be recorded while the finger remains held', failure['error'])
        with self.assertRaisesRegex(ValueError, 'Exactly one genuine passing'):
            collector.validate_test(root)

    def test_actual_ja_commit_does_not_clear_failed_acquisition(self):
        root = RAW / 'ja'
        rows = collector.v4.load_evidence(root)
        result = collector.validate_held_commit(root, rows, 'concept-a-l10n-swipe', 'left', 'ja')
        self.assertEqual((result['beforeEvents'], result['afterEvents']), (0, 1))
        self.assertEqual((result['beforeIndex'], result['afterIndex']), (1, 2))
        with self.assertRaisesRegex(ValueError, 'Exactly one genuine passing'):
            collector.validate_test(root)

    def test_actual_de_ar_passes_remain_diagnostic_not_common_attempt_pass(self):
        for language in ('de', 'ar'):
            result, _, _ = collector.validate_test(RAW / language)
            self.assertEqual(result['status'], 'PASS')
        summary = json.loads((RAW / 'ja/summary.json').read_text(encoding='utf-8'))
        self.assertEqual((summary['passedTests'], summary['failedTests'], summary['skippedTests']), (0, 1, 0))


if __name__ == '__main__':
    unittest.main(verbosity=2)
