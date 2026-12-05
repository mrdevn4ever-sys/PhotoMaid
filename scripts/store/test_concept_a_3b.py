#!/usr/bin/env python3
"""Variant 3b structural/retained-AX controls. Never native capture approval.

Retained real screenshots are used only for crop/adapter regression. No newly
synthesized OCR, PhotoKit result, full capture provenance or UI is produced.
"""
import copy
import inspect
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from PIL import Image

import concept_a_3b_contract as contract
import concept_a_locales as locales
import collect_concept_a_l10n_provenance as collector
import render_concept_a_localized_1320 as renderer
import audit_concept_a_localized_1320 as auditor

ROOT = locales.ROOT
BASE = 'e407c4f03768ed462cb68bf40f73b1a88765a88b'


class Variant3bControls(unittest.TestCase):
    def test_50_locale_variants_and_twelve_source_contract(self):
        for store in locales.LOCALES:
            row = locales.resolve(store)
            names = contract.screens(row['language'])
            self.assertEqual(len(names), 12)
            self.assertEqual(len(set(names)), 12)
            self.assertEqual(row['language'] == 'en', store in contract.EN_STORES)
            self.assertEqual('concept-a-delete-confirm' in names, store in contract.EN_STORES)
            self.assertEqual('concept-a-trash-detail' in names, store not in contract.EN_STORES)
        self.assertEqual(len(contract.EN_STORES), 4)
        self.assertEqual(set(collector.SCREENS), set(contract.LEGACY_SCREENS))
        self.assertEqual(renderer.three_b.SCENE, contract.SCENE)
        self.assertNotIn('import render_concept', inspect.getsource(auditor))
        self.assertNotIn('import concept_a_3b_contract', inspect.getsource(auditor))

    def test_shipped_trash_text_and_exact_count_two(self):
        strings = json.loads((ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
        languages = {locales.resolve(s)['language'] for s in locales.LOCALES}
        self.assertEqual(len(languages), 45)
        for language in languages:
            values = contract.templates(strings, language)
            self.assertEqual(set(values), {'basket', 'basket_count', 'basket_intro', 'basket_empty_media'})
        self.assertTrue(contract.count_format_matches('2 im Papierkorb', '%lld im Papierkorb'))
        self.assertTrue(contract.count_format_matches('٢ im Papierkorb', '%lld im Papierkorb'))
        for bad in ('3 im Papierkorb', '2 in Trash', '%lld im Papierkorb', '02 im Trash'):
            self.assertFalse(contract.count_format_matches(bad, '%lld im Papierkorb'))
        self.assertFalse(contract.count_format_matches('Noch nichts', 'Nothing deleted'))

    def test_only_explicit_same_state_trash_detail_duplicate_is_legal(self):
        rows = [{'file': 'screenshots/' + n + '.png', 'sha256': str(i)}
                for i, n in enumerate(contract.screens('de'))]
        full = next(r for r in rows if r['file'] == 'screenshots/concept-a-trash.png')
        detail = next(r for r in rows if r['file'] == 'screenshots/concept-a-trash-detail.png')
        with self.assertRaises(ValueError):
            contract.duplicate_sources(rows, 'de')
        detail['sha256'] = full['sha256']
        contract.duplicate_sources(rows, 'de')
        with self.assertRaises(ValueError):
            contract.duplicate_sources(rows, 'en')
        changed = copy.deepcopy(rows)
        changed[-1]['sha256'] = full['sha256']
        with self.assertRaises(ValueError):
            contract.duplicate_sources(changed, 'de')

    def test_system_english_and_price_words_are_rejected_not_painted(self):
        for text in ('Allow “GaleriQ” to delete 2 photos?', 'Don’t Allow', "Don't Allow", 'Delete 2 photos'):
            self.assertIsNotNone(contract.SYSTEM_ENGLISH.search(text))
        for text in ('Free up space', 'freely', 'ad-free', 'freed', 'kostenlos', 'PhotoMaid', '$4.99'):
            self.assertIsNotNone(contract.FORBIDDEN.search(text))
        self.assertIsNone(contract.SYSTEM_ENGLISH.search('2 Fotos und Videos entfernen'))
        self.assertIsNone(contract.FORBIDDEN.search('Noch ist nichts gelöscht.'))

    def test_missing_receipt_and_old_system_scene_cannot_unlock_3b(self):
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as folder:
            root = Path(folder)
            with self.assertRaises(FileNotFoundError):
                contract.validate(root, locales.resolve('de-DE'), {})
            (root / 'localized-trash-3b.json').write_text(json.dumps({
                'schema': 1, 'status': 'PASS', 'variant': 'r5-english-ios-dialog',
                'dialogOpened': True}), encoding='utf-8')
            for function in (lambda: contract.validate(root, locales.resolve('de-DE'), {}),
                             lambda: auditor.independent_3b(root, locales.resolve('de-DE'))):
                with self.assertRaises(ValueError):
                    function()
            for function in (lambda: renderer.checked_source_review(root, {}, {}),
                             lambda: auditor.independent_run_review(root, {'run': {}}, {})):
                with self.assertRaises((FileNotFoundError, ValueError)):
                    function()

    def test_production_and_approved_copy_export_bytes_unchanged_from_baseline(self):
        paths = subprocess.check_output(['git', 'diff', '--name-only', BASE, '--', 'PhotoMaid', 'Sources',
            'project.yml', 'app-store/concepts/A/r5', 'app-store/concepts/A/r5-copy-en.json',
            'app-store/concepts/A/locales/r5-copy-50.json'], cwd=ROOT, text=True)
        self.assertEqual(paths.strip().splitlines(), ['PhotoMaid/App/StoreCapture.swift',
                                                     'PhotoMaid/Features/Feed/FeedViewModel.swift'])
        # Owner-authorized read-only machine diagnostics are QA/simulator-only.
        path = 'PhotoMaid/Features/Feed/FeedViewModel.swift'
        old_feed = subprocess.check_output(['git', 'show', BASE + ':' + path], cwd=ROOT).decode().replace('\r\n', '\n')
        new_feed = (ROOT / path).read_text(encoding='utf-8')
        import re
        def without_qa(value):
            return re.sub(r'^#if QA_FIXTURES && targetEnvironment\(simulator\)\n.*?^#endif\n', '',
                          value, flags=re.M | re.S)
        self.assertEqual(without_qa(old_feed), without_qa(new_feed))
        # The sole app-target addition is a public read-only value in an
        # existing file wholly compiled out without QA_FIXTURES + simulator.
        observer = ROOT / 'PhotoMaid/App/StoreCapture.swift'
        old = subprocess.check_output(['git', 'show', BASE + ':PhotoMaid/App/StoreCapture.swift'], cwd=ROOT).decode().replace('\r\n', '\n')
        new = observer.read_text(encoding='utf-8')
        addition = '                "preferredContentSizeCategory": UIApplication.shared.preferredContentSizeCategory.rawValue,\n'
        self.assertEqual(new.count(addition), 1)
        self.assertTrue(new.startswith('#if QA_FIXTURES && targetEnvironment(simulator)\n'))
        self.assertEqual(new.replace(addition, ''), old)
        self.assertEqual(contract.sha(ROOT / 'app-store/concepts/A/r5/en-US/03-confirm-delete.png'),
                         '1d4ae5bf368d8126d951ec5bcf69bf24a037e5ece024443ca2b4a6666ac14144')
        self.assertEqual(contract.sha(ROOT / 'app-store/concepts/A/v5-copy-en.json'),
                         '32601fab61a073a30b82e34dca6879929691f286bcbf9c015f9bd21711b60857')
        self.assertEqual(contract.sha(ROOT / 'scripts/store/audit_concept_a_1320.py'),
                         '61d28a5997832eb86193efdbb837f982c5e9616f8415e911732d2487b578fe25')

    def test_test09_only_adds_genuine_capture_helper_and_preserves_legacy_methods(self):
        import re
        old = subprocess.check_output(['git', 'show', BASE + ':PhotoMaidUITests/AppStoreCaptureTests.swift'], cwd=ROOT).decode().replace('\r\n', '\n')
        new = (ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
        # Owner-authorized normal RTL navigation now includes Hebrew/Urdu.
        # Normalize only these four exact legacy conditions; the dedicated
        # regression rejects ar-only, missing/extra RTL sets and all other edits.
        from test_concept_a_rtl_capture_routes import validate as validate_rtl_routes
        self.assertTrue(validate_rtl_routes(new))
        from test_concept_a_editor_rail import restore_legacy_editor_scope
        new = restore_legacy_editor_scope(new)
        self.assertEqual(old.count('language == "ar"'), 4)
        old = old.replace('language == "ar"', '["ar", "he", "ur"].contains(language)')
        def methods(text):
            return {m[1]: m[0] for m in re.finditer(r'^    (?:(?:private|override) )?func (\w+)\b.*?^    }', text, re.M | re.S)}
        before, after = methods(old), methods(new)
        self.assertEqual(set(before) - set(after), set())
        self.assertEqual({n for n in before if before[n] != after[n]}, {'test09ConceptALocalizedStoreScreenshots', 'holdSwipe'})
        self.assertEqual(set(after) - set(before), {'captureConceptATrash3b', 'conceptALocalizedAwaitHeldCommit'})
        from test_concept_a_3b_smoke04_regressions import restore_legacy_held_scope
        self.assertEqual(methods(restore_legacy_held_scope(new))['holdSwipe'], before['holdSwipe'])
        helper = after['captureConceptATrash3b']
        for forbidden in ('.tap()', 'swipeFeed(', '.swipeUp()', 'deleteAssets', 'setValue('):
            self.assertNotIn(forbidden, helper)
        for required in ('app.staticTexts.matching', 'button.isHittable', 'bounds.contains(button.frame)',
                         'XCUIScreen.main.screenshot()', 'copyItem(at: screenshot', 'copyItem(at: ax',
                         'VNImageRequestHandler(cgImage: cg', '"dialogOpened": false'):
            self.assertIn(required, helper)

    def test_retained_real_ax_geometry_not_new_capture_approval(self):
        folder = os.environ.get('GALERIQ_3B_RETAINED_ROOT')
        if not folder:
            self.skipTest('Optional immutable retained-AX adapter check; NOT new capture approval')
        strings = json.loads((ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
        for language in ('de', 'ar', 'ja'):
            root = Path(folder) / language
            tree = (root / 'screenshots/concept-a-trash.txt').read_text(encoding='utf-8')
            anchors = []
            for key, template in contract.templates(strings, language).items():
                role = 'Button' if key == 'basket_empty_media' else 'StaticText'
                matches = [line for line in tree.splitlines() if line.lstrip().startswith(role + ',') and
                           contract.count_format_matches(contract.quoted(line, 'label') or '', template) and
                           contract.frame_from_line(line)['height'] >= (30 if key == 'basket' else 10)]
                self.assertEqual(len(matches), 1, (language, key))
                anchors.append({'key': key, 'frame': contract.frame_from_line(matches[0])})
            specs = contract.detail_specs(anchors)
            with Image.open(root / 'screenshots/concept-a-trash.png') as native:
                self.assertEqual(native.size, (1206, 2622))
                for spec in specs:
                    cropped = native.crop(spec['crop'])
                    box = spec['box']
                    self.assertLessEqual(box[2] - box[0], cropped.width)
                    self.assertLessEqual(box[3] - box[1], cropped.height)
            changed = copy.deepcopy(anchors)
            changed[-1]['frame']['y'] = 900
            with self.assertRaises(ValueError):
                contract.detail_specs(changed)


if __name__ == '__main__':
    unittest.main(verbosity=2)
