#!/usr/bin/env python3
"""Smoke-03 real-source regressions. Never new native capture/visual approval."""
import copy
import inspect
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

import concept_a_3b_contract as contract
import concept_a_locales as locales
import audit_concept_a_localized_1320 as auditor
import run_concept_a_l10n_shard as runner

ROOT = locales.ROOT


class Smoke03Controls(unittest.TestCase):
    def actual_root(self, language):
        # No skip: this suite's acceptance requires the retained actual attempt.
        folder = Path(os.environ['GALERIQ_3B_SMOKE03_ROOT']) / language
        self.assertTrue((folder / 'screenshots/concept-a-trash.png').is_file())
        return folder

    def test_language_specific_real_system_size_policy(self):
        inventory = locales.validate()
        languages = sorted({row['language'] for row in locales.LOCALES.values()})
        self.assertEqual(len(languages), inventory['ui_languages'])
        for language in languages:
            expected = ('large', 'UICTContentSizeCategoryL') if language == 'en' else (
                ('extra-small', 'UICTContentSizeCategoryXS') if language == 'de' else
                ('medium', 'UICTContentSizeCategoryM'))
            self.assertEqual(contract.text_size_policy(language), expected, language)

    def test_runner_and_native_assertions_bind_the_actual_system_policy(self):
        capture = inspect.getsource(runner.capture)
        self.assertIn("content_size = three_b.text_size_policy(row['language'])[0]", capture)
        self.assertIn("'simctl', 'ui', udid, 'content_size', content_size", capture)
        self.assertIn("'simctl', 'ui', udid, 'content_size', output=folder / 'content-size.txt'", capture)
        self.assertLess(capture.index("'content_size', content_size"), capture.index("'scripts/store/capture.sh'"))
        swift = (ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
        self.assertIn('(language == "de" ? "UICTContentSizeCategoryXS" : "UICTContentSizeCategoryM")', swift)
        for token in ('.dynamicTypeSize(', '.environment(\\.sizeCategory', 'preferredContentSizeCategory ='):
            self.assertNotIn(token, capture)

    def test_real_german_footer_still_fails_both_unchanged_geometry_gates(self):
        root = self.actual_root('de')
        tree = (root / 'screenshots/concept-a-trash.txt').read_text(encoding='utf-8').split('Path to element:', 1)[0]
        catalog = json.loads((ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
        expected = catalog['basket_media_footer']['localizations']['de']['stringUnit']['value']
        footer_line, = [line for line in tree.splitlines() if line.lstrip().startswith('StaticText,') and contract.quoted(line, 'label') == expected]
        button_line, = [line for line in tree.splitlines() if line.lstrip().startswith('Button,') and contract.quoted(line, 'label') == '2 Fotos und Videos entfernen']
        frame = contract.frame_from_line(footer_line)
        button = contract.frame_from_line(button_line)
        self.assertEqual(frame, {'x': 20.0, 'y': 701.3, 'width': 362.0, 'height': 57.7})
        self.assertGreater(frame['y'] + frame['height'], button['y'] - 32)
        footer = {'key': 'basket_media_footer', 'actualRole': 'StaticText', 'actualLabel': expected,
                  'frame': frame, 'unobscuredMaxY': button['y'] - 32}
        for check in (contract.footer_geometry, auditor.independent_footer):
            with self.assertRaisesRegex(ValueError, 'bottom bar'):
                check(footer, tree, expected, button)

    def test_real_arabic_japanese_complete_adapters_unchanged(self):
        catalog = json.loads((ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
        for language, store in (('ar', 'ar-SA'), ('ja', 'ja')):
            root = self.actual_root(language)
            result = contract.validate(root, locales.resolve(store), catalog)
            self.assertEqual(result['status'], 'PASS')
            self.assertEqual(auditor.independent_3b(root, locales.resolve(store)), result['native_details'])

    def copy_actual_ja(self, destination):
        root = self.actual_root('ja')
        files = ('localized-trash-3b.json', 'localized-trash-3b-system.txt', 'concept-a-evidence.json',
                 'content-size.txt', 'capture_provenance.json', 'screenshots/concept-a-trash.png',
                 'screenshots/concept-a-trash-detail.png', 'screenshots/concept-a-trash.txt',
                 'screenshots/concept-a-trash-detail.txt')
        for file in files:
            target = destination / file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / file, target)
        return json.loads((destination / 'localized-trash-3b.json').read_text(encoding='utf-8'))

    def assert_both_reject_size(self, root):
        catalog = json.loads((ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
        with self.assertRaisesRegex(ValueError, 'text-size|category'):
            contract.validate(root, locales.resolve('ja'), catalog)
        with self.assertRaisesRegex(ValueError, 'text-size|category'):
            auditor.independent_3b(root, locales.resolve('ja'))

    def test_real_setting_mismatch_rejected_without_weakening_observations(self):
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as folder:
            root = Path(folder)
            self.copy_actual_ja(root)
            (root / 'content-size.txt').write_text('extra-small\n', encoding='utf-8')
            self.assert_both_reject_size(root)

    def test_final_actual_public_readback_required_not_earlier_ready_sample(self):
        for checkpoint in ('l10n-initial-library', 'l10n-trash-3b-captured'):
            with self.subTest(checkpoint=checkpoint), tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as folder:
                root = Path(folder)
                self.copy_actual_ja(root)
                path = root / 'concept-a-evidence.json'
                observations = json.loads(path.read_text(encoding='utf-8'))
                actual = [item for item in observations if item['checkpoint'] == checkpoint][-1]
                changed = copy.deepcopy(actual)
                changed['state']['preferredContentSizeCategory'] = 'UICTContentSizeCategoryL'
                observations.append(changed)  # Negative mutation only, never a native-result fixture.
                path.write_text(json.dumps(observations, ensure_ascii=False), encoding='utf-8')
                proof_path = root / 'capture_provenance.json'
                provenance = json.loads(proof_path.read_text(encoding='utf-8'))
                provenance['gates']['actual_photokit']['native_observation_sha256'] = contract.sha(path)
                proof_path.write_text(json.dumps(provenance, ensure_ascii=False), encoding='utf-8')
                self.assert_both_reject_size(root)


if __name__ == '__main__':
    unittest.main(verbosity=2)
