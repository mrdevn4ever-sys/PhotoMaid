"""Offline tests for exact 50 × 10 release staging; synthetic fixtures never ship."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
import stage_concept_a_release as stage


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ReleaseStageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR'))
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'source'
        self.source.mkdir()
        self.target = self.root / 'release' / 'app-store' / 'screenshots'
        self.report = self.root / 'release' / 'docs' / 'review' / 'audit.json'
        self.contact = self.report.with_name('contact.jpg')
        self.icc = b'test-icc'
        self.patches = [patch.object(stage, 'SIZE', (12, 24)),
                        patch.object(stage, 'CONTACT_SIZE', (100, 120)),
                        patch.object(stage, 'ICC_SHA256', hashlib.sha256(self.icc).hexdigest()),
                        patch.object(stage, 'TARGET', self.target),
                        patch.object(stage, 'REPORT', self.report),
                        patch.object(stage, 'CONTACT', self.contact)]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)
        self.locales = stage.APPLE_LOCALES
        self.prototype = self.root / 'template.png'
        Image.new('RGB', stage.SIZE, 'white').save(self.prototype, icc_profile=self.icc)
        rows = []
        for loc in self.locales:
            folder = self.source / loc
            folder.mkdir()
            ui_language = 'en' if loc in stage.ENGLISH_STORES else loc.split('-')[0]
            variant = ('r5-english-ios-dialog' if loc in stage.ENGLISH_STORES
                       else '3b-native-app-trash-no-dialog')
            native = {}
            outputs = []
            for pos, (name, source) in enumerate(stage.SLOTS, 1):
                shutil.copyfile(self.prototype, folder / name)
                value = sha(folder / name)
                native['screenshots/' + source] = {'sha256': value}
                outputs.append({'file': name, 'source': 'screenshots/' + source,
                                'sha256': value, 'source_sha256': value,
                                'image3_variant': variant if pos == 3 else None})
            native['screenshots/concept-a-trash-detail.png'] = {'sha256': outputs[2]['sha256']}
            native['screenshots/concept-a-wordmark.png'] = {'sha256': outputs[0]['sha256']}
            (folder / '00-overview.jpg').write_bytes(b'fixture')
            (folder / '00-search-preview.jpg').write_bytes(b'fixture')
            manifest = {'schema': 1, 'store_locale': loc, 'ui_language': ui_language,
                        'canvas': list(stage.SIZE), 'status': 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN',
                        'master_sha256': stage.MASTER_SHA256,
                        'copy_bundle_sha256': stage.COPY_SHA256,
                        'srgb_icc_sha256': stage.ICC_SHA256,
                        'provenance_sha256': 'a' * 64, 'store_alias_sha256': 'b' * 64,
                        'review_bindings': {'synthetic': 'TEST_ONLY'},
                        'image3_variant': variant,
                        'capture': {'run_id': '123', 'run_attempt': '1',
                                    'commit': 'c' * 40, 'branch': 'hermes/store-concept-a-en',
                                    'language': ui_language, 'representative': loc},
                        'native_inputs': native, 'outputs': outputs}
            path = folder / 'preview-manifest.json'
            path.write_text(json.dumps(manifest), encoding='utf-8')
            rows.append({'store_locale': loc, 'ui_language': ui_language,
                         'preview_manifest_sha256': sha(path),
                         'native_provenance_sha256': 'a' * 64,
                         'alias_sha256': 'b' * 64})
        contact = self.source / '00-locale-contact-sheet.jpg'
        Image.new('RGB', stage.CONTACT_SIZE, 'white').save(contact, 'JPEG')
        index = {'schema': 1, 'status': 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN',
                 'master_sha256': stage.MASTER_SHA256,
                 'copy_bundle_sha256': stage.COPY_SHA256, 'ui_language_count': 45,
                 'locales': rows, 'store_locale_count': 50, 'slot_count': 500,
                 'full_50_locale_set': True,
                 'contact_sheet': {'file': contact.name, 'columns': 5, 'rows': 10,
                                   'cell': [420, 280], 'store_locale_count': 50,
                                   'sha256': sha(contact)}}
        (self.source / 'preview-index.json').write_text(json.dumps(index), encoding='utf-8')

    def edit_manifest(self, loc, change):
        path = self.source / loc / 'preview-manifest.json'
        manifest = json.loads(path.read_text(encoding='utf-8'))
        change(manifest)
        path.write_text(json.dumps(manifest), encoding='utf-8')
        index_path = self.source / 'preview-index.json'
        index = json.loads(index_path.read_text(encoding='utf-8'))
        row = next(r for r in index['locales'] if r['store_locale'] == loc)
        row['preview_manifest_sha256'] = sha(path)
        index_path.write_text(json.dumps(index), encoding='utf-8')

    def test_stages_ordered_hash_identical_500_files(self):
        receipt = stage.stage(self.source)
        self.assertEqual((receipt['locale_count'], receipt['file_count']), (50, 500))
        self.assertEqual(receipt['final_visual_qa'], 'NOT RUN')
        self.assertEqual(len(list(self.target.glob('*/*.png'))), 500)
        self.assertTrue((self.target / self.locales[0] / '01.png').is_file())
        self.assertTrue((self.target / self.locales[-1] / '10.png').is_file())
        self.assertEqual(sha(self.contact), receipt['contact_sheet_sha256'])
        self.assertEqual(len(json.loads(self.report.read_text())['locales']), 50)
        with self.assertRaisesRegex(ValueError, 'overwrite'):
            stage.stage(self.source)

    def test_rejects_tampered_source_before_write(self):
        bad = self.source / self.locales[0] / stage.SLOTS[0][0]
        Image.new('RGB', stage.SIZE, 'black').save(bad, icc_profile=self.icc)
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            stage.stage(self.source)
        self.assertFalse(self.target.exists())

    def test_rejects_missing_locale_file_before_write(self):
        (self.source / self.locales[-1] / stage.SLOTS[-1][0]).unlink()
        with self.assertRaisesRegex(ValueError, 'Unexpected/missing files'):
            stage.stage(self.source)
        self.assertFalse(self.target.exists())

    def test_rejects_missing_source_sha_or_zero_capture_attempt(self):
        loc = self.locales[0]
        self.edit_manifest(loc, lambda m: m['outputs'][0].pop('source_sha256'))
        with self.assertRaisesRegex(ValueError, 'native hash'):
            stage.inventory(self.source)
        self.edit_manifest(loc, lambda m: m['outputs'][0].update(
            source_sha256=m['native_inputs'][m['outputs'][0]['source']]['sha256']))
        self.edit_manifest(loc, lambda m: m['capture'].update(run_attempt='0'))
        with self.assertRaisesRegex(ValueError, 'attempt'):
            stage.inventory(self.source)

    def test_rejects_unapproved_master_alias_and_srgb_profile(self):
        path = self.source / 'preview-index.json'
        index = json.loads(path.read_text(encoding='utf-8'))
        index['master_sha256'] = 'f' * 64
        path.write_text(json.dumps(index), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'binding'):
            stage.inventory(self.source)
        index['master_sha256'] = stage.MASTER_SHA256
        index['locales'][0]['alias_sha256'] = 'f' * 64
        path.write_text(json.dumps(index), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'provenance'):
            stage.inventory(self.source)
        index['locales'][0]['alias_sha256'] = 'b' * 64
        path.write_text(json.dumps(index), encoding='utf-8')
        loc = self.locales[0]
        png = self.source / loc / stage.SLOTS[0][0]
        Image.new('RGB', stage.SIZE, 'white').save(png, icc_profile=b'wrong-profile')
        altered = sha(png)
        def replace_hash(manifest):
            row = manifest['outputs'][0]
            row['sha256'] = altered
            row['source_sha256'] = altered
            manifest['native_inputs'][row['source']]['sha256'] = altered
        self.edit_manifest(loc, replace_hash)
        with self.assertRaisesRegex(ValueError, 'sRGB ICC'):
            stage.inventory(self.source)

    def test_rejects_wrong_contact_geometry(self):
        contact = self.source / '00-locale-contact-sheet.jpg'
        Image.new('RGB', (20, 20), 'white').save(contact, 'JPEG')
        path = self.source / 'preview-index.json'
        index = json.loads(path.read_text(encoding='utf-8'))
        index['contact_sheet']['sha256'] = sha(contact)
        path.write_text(json.dumps(index), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Contact sheet'):
            stage.inventory(self.source)

    def test_failed_promotion_removes_partial_release(self):
        original = stage.os.replace
        calls = []
        def fail_second(origin, destination):
            calls.append(destination)
            if len(calls) == 2:
                raise OSError('synthetic second-promotion failure')
            return original(origin, destination)
        with patch.object(stage.os, 'replace', side_effect=fail_second):
            with self.assertRaisesRegex(OSError, 'synthetic'):
                stage.stage(self.source)
        self.assertFalse(self.target.exists())
        self.assertFalse(self.contact.exists())
        self.assertFalse(self.report.exists())
        self.assertFalse(list(self.report.parent.glob('.galeriq-*')))


if __name__ == '__main__':
    unittest.main()
