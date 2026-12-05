#!/usr/bin/env python
"""Negative-only contract tests; no fabricated localized Store UI is rendered.

Tiny 1-pixel synthetic PNGs are used solely to prove rejection of mutated
hashes/invalid native geometry. They are never accepted or exported as UI.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_concept_a_localized_1320 as technical
import locale_text_hb as hb
import render_concept_a_localized_1320 as renderer


class LocalizedConceptAContract(unittest.TestCase):
    def test_closed_master_and_50_copy_mapping(self):
        master, bundle, required = renderer.master_contract()
        self.assertEqual(len(master['slots']), 10)
        self.assertEqual(len(bundle['locales']), 50)
        self.assertEqual(len({v['language'] for v in bundle['locales'].values()}), 45)
        self.assertEqual(len(required), 12)
        self.assertEqual(required, {'screenshots/' + name for name in (
            {slot['source'] for slot in master['slots']} |
            {detail['source'] for slot in master['slots'] for detail in slot.get('details', [])})})
        self.assertEqual(renderer.NATIVE_NAMES, {name: name for name in (
            {slot['source'] for slot in master['slots']} |
            {detail['source'] for slot in master['slots'] for detail in slot.get('details', [])})})
        self.assertEqual(technical.MAPPING, {})
        self.assertIn('screenshots/concept-a-large-files.png', required)
        self.assertIn('screenshots/concept-a-trash.png', required)
        self.assertEqual(set(renderer.parse_selection('all')), set(bundle['locales']))
        for bad in ('en-US,en-US', 'en', 'ar', 'de-DE,', 'EN-US'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                renderer.parse_selection(bad)

    def test_english_native_provenance_rejected_for_arabic(self):
        # Even perfect-looking hash metadata cannot turn en UI into ar native UI.
        en = renderer.locale_map.resolve('en-US')
        proof = {'schema_version': 3, 'status': 'PASS', 'errors': [],
                 'scene': renderer.three_b.SCENE, 'locale': en,
                 'run': {'store_locale': 'en-US', 'language': 'en', 'region': 'US',
                         'apple_locale': 'en_US', 'branch': renderer.BRANCH,
                         'commit': 'a'*40, 'run_id': '123', 'run_attempt': '1',
                         'workflow_url': 'https://github.com/example/repo/actions/runs/123/attempts/1',
                         'store_locales': ['en-US']}}
        alias = {'schema': 1, 'store_locale': 'ar-SA', 'ui_language': 'ar',
                 'store_region': 'SA', 'capture_store_locale': 'en-US',
                 'capture_apple_locale': 'en_US', 'capture_region': 'US',
                 'same_native_region': False, 'native_provenance_sha256': 'b'*64,
                 'native_capture_status': 'PASS', 'marketing_copy_status': 'NOT RUN'}
        with self.assertRaisesRegex(ValueError, 'English/cross-language'):
            renderer.validate_locale_binding('ar-SA', proof, alias, 'b'*64)
        # The independently implemented technical readback rejects it too,
        # before needing any image files or purporting to approve native UI.
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
            with self.assertRaisesRegex(ValueError, 'English substitution'):
                technical.native_records(Path(tmp), proof, alias, 'ar-SA', set())

    def test_mutated_source_hash_and_fake_native_dimensions_rejected(self):
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
            root = Path(tmp)
            (root / 'screenshots').mkdir()
            path = root / 'screenshots/concept-a-swipe.png'
            # Synthetic 1x1 test-only raster, deliberately NOT a native capture.
            Image.new('RGB', (1, 1), (33, 44, 55)).save(path)
            record = {'file': 'screenshots/concept-a-swipe.png', 'sha256': 'f'*64,
                      'width': 1206, 'height': 2622, 'mode': 'RGB'}
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                renderer.validate_native_file(root, record['file'], record)
            record['sha256'] = renderer.sha(path)
            with self.assertRaisesRegex(ValueError, 'Wrong native PNG'):
                renderer.validate_native_file(root, record['file'], record)
            # A changed byte after a valid hash declaration is equally rejected.
            frozen = record['sha256']
            Image.new('RGB', (1, 1), (34, 44, 55)).save(path)
            record['sha256'] = frozen
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                renderer.validate_native_file(root, record['file'], record)

    def test_alias_wrong_hash_and_run_attempt_rejected(self):
        ar = renderer.locale_map.resolve('ar-SA')
        sha = 'a'*64
        run = {'store_locale': ar['store_locale'], 'language': ar['language'],
               'region': ar['region'], 'apple_locale': ar['apple_locale'],
               'commit': 'b'*40, 'branch': renderer.BRANCH, 'run_id': '345',
               'run_attempt': '2', 'workflow_url': 'https://github.com/o/r/actions/runs/345/attempts/2',
               'store_locales': ['ar-SA']}
        p = {'schema_version': 3, 'status': 'PASS', 'errors': [],
             'scene': renderer.three_b.SCENE, 'locale': ar,
             'run': run, 'native_xctest': {'status': 'PASS', 'test': renderer.TEST,
                                         'passed': 1, 'failed': 0, 'skipped': 0},
             'gates': {key: {'status': 'PASS'} for key in (
                 'fixture', 'native_xctest', 'actual_photokit', 'source_pixels',
                 'approved_scene_states', 'native_settings', 'ui_localization', 'app_and_device', 'image3_variant', 'editor_rail')},
             'image3_variant': '3b-native-app-trash-no-dialog',
             'visual_qa': 'NOT RUN', 'native_dialog_language_and_appearance': 'NOT APPLICABLE'}
        p['gates']['image3_variant']['variant'] = '3b-native-app-trash-no-dialog'
        p['gates']['run_pins'] = {'commit': run['commit'], 'run_attempt': '2'}
        alias = {'schema': 1, 'store_locale': 'ar-SA', 'ui_language': 'ar',
                 'store_region': 'SA', 'capture_store_locale': 'ar-SA',
                 'capture_apple_locale': 'ar_SA', 'capture_region': 'SA',
                 'same_native_region': True, 'native_provenance_sha256': sha,
                 'native_capture_status': 'PASS', 'marketing_copy_status': 'NOT RUN'}
        alias.update({'run_id': '345', 'run_attempt': '2', 'capture_commit': 'b'*40,
                      'image3_variant': '3b-native-app-trash-no-dialog', 'native_sources_sha256': {}})
        self.assertEqual(renderer.validate_locale_binding('ar-SA', p, alias, sha)['run_attempt'], '2')
        alias['native_provenance_sha256'] = 'c'*64
        with self.assertRaisesRegex(ValueError, 'alias'):
            renderer.validate_locale_binding('ar-SA', p, alias, sha)
        alias['native_provenance_sha256'] = sha
        p['run']['run_attempt'] = '0'
        with self.assertRaisesRegex(ValueError, 'attempt'):
            renderer.validate_locale_binding('ar-SA', p, alias, sha)
        p['run']['run_attempt'] = '2'
        p['run']['workflow_url'] = 'https://github.com/o/r/actions/runs/345/attempts/3'
        with self.assertRaisesRegex(ValueError, 'attempt'):
            renderer.validate_locale_binding('ar-SA', p, alias, sha)

    def test_right_rails_for_all_rtl_and_no_clipping(self):
        _, bundle, _ = renderer.master_contract()
        for store in ('ar-SA', 'he', 'ur-PK'):
            entry = bundle['locales'][store]['slots'][0]
            heading = hb.layout_text(' '.join(entry['headline_lines']), store, renderer.HEAD,
                                     110, 42, forced_lines=entry['headline_lines']).receipt()
            caption = hb.layout_text(entry['subtitle'], store, renderer.SUB, 57, 35,
                                     role='subtitle', max_lines=2).receipt()
            self.assertEqual((heading['direction'], caption['direction']), ('rtl', 'rtl'))
            self.assertEqual((heading['ink_bbox'][2], caption['ink_bbox'][2]), (1224, 1224))
            self.assertLessEqual(len(heading['lines']), 2)
            for layout in (heading, caption):
                x0, y0, x1, y1 = layout['box']
                a, b, c, d = layout['ink_bbox']
                self.assertTrue(x0 <= a < c <= x1 and y0 <= b < d <= y1)

    def test_technical_patch_rejects_mutated_ui_pixel_and_upscale(self):
        # Unit geometry only, not a simulated app screen or a Store export.
        native = Image.new('RGB', (200, 200), (31, 62, 93))
        canvas = Image.new('RGB', renderer.SIZE, (0, 0, 0))
        canvas.paste(native.resize((100, 100)), (20, 20))
        technical.compare_patch(canvas, native, [0, 0, 200, 200], [20, 20, 120, 120],
                                'synthetic unit only', pad=10)
        canvas.putpixel((70, 70), (31, 62, 94))
        with self.assertRaisesRegex(ValueError, 'Interior native pixels differ'):
            technical.compare_patch(canvas, native, [0, 0, 200, 200], [20, 20, 120, 120],
                                    'synthetic unit only', pad=10)
        with self.assertRaisesRegex(ValueError, 'No-upscale'):
            technical.compare_patch(canvas, native, [0, 0, 50, 50], [20, 20, 120, 120],
                                    'synthetic unit only', pad=10)

    def test_absent_native_roots_do_not_create_output(self):
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
            output = Path(tmp) / 'unwritten-preview'
            source = Path(tmp) / 'native-roots'
            source.mkdir()
            with self.assertRaisesRegex(ValueError, 'native capture root missing'):
                renderer.render(source, output, ['de-DE'])
            self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
