#!/usr/bin/env python3
"""Smoke-01 real retained-AX/source controls, NOT a new native/visual PASS.

No fixture edits, fake captures or invented native results. The actual Japanese
footer must FAIL this new geometry gate; Arabic is a retained positive control.
"""
import copy
import inspect
import json
import os
from pathlib import Path
import re
import tempfile
import unittest

import concept_a_3b_contract as contract
import concept_a_locales as locales
import audit_concept_a_localized_1320 as auditor
import run_concept_a_l10n_shard as runner

ROOT = locales.ROOT


class Smoke01Controls(unittest.TestCase):
    def test_localized_drag_is_one_real_input_with_exact_ledger_and_ready_asset(self):
        source = (ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
        body = re.search(r'^    func test09ConceptALocalizedStoreScreenshots\b.*?^    }', source, re.M | re.S)[0]
        helper = body.split('        func localizedDecision(', 1)[1].split('\n        do {', 1)[0]
        self.assertEqual(helper.count('thenDragTo:'), 1)
        for token in ('XCUIGestureVelocity(rawValue: 320)', 'thenHoldForDuration: 0.8',
                      'beforeEvents + 1', 'beforeIndex + 1', '== expectedID', '== nextID',
                      '== disposition', 'feed["loadState"] as? String == "ready"',
                      'conceptAV4Still(checkpoint + "-result")', '"status": passed ? "PASS" : "FAIL"'):
            self.assertIn(token, helper)
        self.assertNotIn('swipeFeed(', body)
        # Slow native input is outside the bounded result poll, never repeated.
        self.assertLess(helper.index('thenDragTo:'), helper.index('while !committed(after)'))
        self.assertLess(helper.index('conceptAV4Still('), helper.index('try conceptAV4Require(passed'))
        self.assertNotIn('try?', helper)
        self.assertIn('"left" ? "markedForCleanup" : "kept"', helper)
        self.assertIn('holdSwipe("left", still: "concept-a-l10n-swipe"', body)
        self.assertIn('"l10n-second-trash-drag"', body)
        self.assertIn('"l10n-keep-drag"', body)

    def test_system_size_is_real_readback_not_product_font_override(self):
        source = inspect.getsource(runner.capture)
        self.assertIn("content_size = three_b.text_size_policy(row['language'])[0]", source)
        self.assertEqual(contract.text_size_policy('en'), ('large', 'UICTContentSizeCategoryL'))
        self.assertEqual(contract.text_size_policy('de'), ('extra-small', 'UICTContentSizeCategoryXS'))
        for language in ('ar', 'ja'):
            self.assertEqual(contract.text_size_policy(language), ('medium', 'UICTContentSizeCategoryM'))
        self.assertIn("'simctl', 'ui', udid, 'content_size', content_size", source)
        self.assertIn("'simctl', 'ui', udid, 'content_size', output=folder / 'content-size.txt'", source)
        self.assertLess(source.index("'content_size', content_size"), source.index("'scripts/store/capture.sh'"))
        for token in ('.dynamicTypeSize(', '.environment(\\.sizeCategory', 'preferredContentSizeCategory ='):
            self.assertNotIn(token, source)
        contract_source = inspect.getsource(contract.validate) + inspect.getsource(contract.text_size_policy)
        audit_source = inspect.getsource(auditor.independent_3b)
        for actual in (contract_source, audit_source):
            self.assertIn("get('schema') == 2", actual)
            self.assertIn('l10n-initial-library', actual)
            self.assertIn('l10n-trash-3b-captured', actual)
            self.assertIn('samples[-1]', actual)
            self.assertIn('UICTContentSizeCategoryM', actual)
            self.assertIn('content-size.txt', actual)

    def test_saved_pixels_precede_failing_complete_footer_gate(self):
        source = (ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
        body = re.search(r'^    private func captureConceptATrash3b\b.*?^    }', source, re.M | re.S)[0]
        self.assertLess(body.index('snap("concept-a-trash"'), body.index('footerFrame.maxY <= footerMaxY'))
        self.assertIn('buttonFrame.minY - 32', body)
        self.assertIn('"schema": 2', body)
        self.assertIn('"nativeFooter"', body)
        self.assertIn('footer.label', body)
        self.assertNotIn('.tap()', body)

    def test_independent_3b_reads_the_provenance_bound_emitted_array(self):
        source = inspect.getsource(auditor.independent_3b)
        self.assertIn('observations = load_observations(', source)
        self.assertIn("load(root / 'capture_provenance.json')", source)
        self.assertIn("get('native_observation_sha256')", source)
        self.assertNotIn("observations = load(root / 'concept-a-evidence.json')", source)

    def test_observation_array_rejects_wrong_container_malformed_rows_and_hash(self):
        # Contract-only malformed JSON controls, never invented native results.
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as folder:
            path = Path(folder) / 'invalid-observations.json'
            for value in ({}, [], [None], ['not an observation'],
                          [{'checkpoint': '', 'state': {}}],
                          [{'checkpoint': 'unit-only', 'state': []}],
                          [{'checkpoint': 1, 'state': {}}]):
                with self.subTest(value=value):
                    path.write_text(json.dumps(value), encoding='utf-8')
                    with self.assertRaisesRegex(ValueError, 'observation array required'):
                        auditor.load_observations(path, auditor.sha(path))
            for digest in (None, '', 'f' * 64, '0' * 63, 'F' * 64):
                with self.subTest(digest=digest), self.assertRaisesRegex(ValueError, 'captured provenance'):
                    auditor.load_observations(path, digest)

    def test_actual_emitted_observation_array_preserved_with_raw_hash(self):
        folder = os.environ.get('GALERIQ_3B_SMOKE01_ROOT')
        if not folder:
            self.skipTest('Retained real emitted arrays required; NOT new native approval')
        for language in ('ar', 'ja'):
            root = Path(folder) / language
            path = root / 'concept-a-evidence.json'
            provenance = json.loads((root / 'capture_provenance.json').read_text(encoding='utf-8'))
            digest = provenance['gates']['actual_photokit']['native_observation_sha256']
            actual = json.loads(path.read_text(encoding='utf-8'))
            self.assertIs(type(actual), list)
            self.assertTrue(actual)
            self.assertEqual(auditor.load_observations(path, digest), actual)
            with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as temporary:
                changed = Path(temporary) / 'changed-bytes.json'
                changed.write_bytes(path.read_bytes() + b'\n')
                with self.assertRaisesRegex(ValueError, 'captured provenance'):
                    auditor.load_observations(changed, digest)
            # The dictionary-only loader must remain strict for other receipts.
            with self.assertRaisesRegex(ValueError, 'JSON object required'):
                auditor.load(path)

    def test_actual_japanese_clip_rejected_and_arabic_full_footer_accepted(self):
        folder = os.environ.get('GALERIQ_3B_SMOKE01_ROOT')
        if not folder:
            self.skipTest('Real smoke-01 AX evidence required; NOT a new capture result')
        catalog = json.loads((ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
        for language in ('ar', 'ja'):
            root = Path(folder) / language
            tree = (root / 'screenshots/concept-a-trash.txt').read_text(encoding='utf-8').split('Path to element:', 1)[0]
            expected = catalog['basket_media_footer']['localizations'][language]['stringUnit']['value']
            leaves = [line for line in tree.splitlines() if line.lstrip().startswith('StaticText,') and
                      contract.quoted(line, 'label') == expected]
            self.assertEqual(len(leaves), 1)
            saved = json.loads((root / 'localized-trash-3b.json').read_text(encoding='utf-8'))
            button = next(a['frame'] for a in saved['anchors'] if a['key'] == 'basket_empty_media')
            footer = {'key': 'basket_media_footer', 'actualRole': 'StaticText', 'actualLabel': expected,
                      'frame': contract.frame_from_line(leaves[0]), 'unobscuredMaxY': button['y'] - 32}
            for function in (contract.footer_geometry, auditor.independent_footer):
                if language == 'ja':
                    with self.assertRaisesRegex(ValueError, 'bottom bar'):
                        function(footer, tree, expected, button)
                else:
                    function(footer, tree, expected, button)
                    broken = copy.deepcopy(footer)
                    broken['frame']['height'] = 1
                    with self.assertRaises(ValueError):
                        function(broken, tree, expected, button)
                    broken = copy.deepcopy(footer)
                    broken['unobscuredMaxY'] += 100
                    with self.assertRaises(ValueError):
                        function(broken, tree, expected, button)


if __name__ == '__main__':
    unittest.main(verbosity=2)
