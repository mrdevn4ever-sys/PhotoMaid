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
        self.patches = [patch.object(stage, 'SIZE', (12, 24)),
                        patch.object(stage, 'TARGET', self.target),
                        patch.object(stage, 'REPORT', self.report),
                        patch.object(stage, 'CONTACT', self.contact)]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)
        self.locales = stage.APPLE_LOCALES
        self.prototype = self.root / 'template.png'
        Image.new('RGB', stage.SIZE, 'white').save(self.prototype, icc_profile=b'test-icc')
        rows = []
        for loc in self.locales:
            folder = self.source / loc
            folder.mkdir()
            outputs = []
            for pos in range(1, 11):
                name = f'{pos:02}-fixture.png'
                shutil.copyfile(self.prototype, folder / name)
                outputs.append({'file': name, 'sha256': sha(folder / name), 'source_sha256': 'a' * 64})
            (folder / '00-overview.jpg').write_bytes(b'fixture')
            (folder / '00-search-preview.jpg').write_bytes(b'fixture')
            manifest = {'store_locale': loc, 'canvas': list(stage.SIZE),
                        'status': 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN',
                        'capture': {'run_id': '123', 'run_attempt': '1',
                                    'commit': 'abc', 'branch': 'test', 'language': 'en'},
                        'outputs': outputs}
            path = folder / 'preview-manifest.json'
            path.write_text(json.dumps(manifest), encoding='utf-8')
            rows.append({'store_locale': loc, 'preview_manifest_sha256': sha(path)})
        (self.source / '00-locale-contact-sheet.jpg').write_bytes(b'fixture-contact')
        index = {'locales': rows, 'store_locale_count': 50, 'slot_count': 500,
                 'full_50_locale_set': True,
                 'contact_sheet': {'file': '00-locale-contact-sheet.jpg',
                                   'store_locale_count': 50,
                                   'sha256': sha(self.source / '00-locale-contact-sheet.jpg')}}
        (self.source / 'preview-index.json').write_text(json.dumps(index), encoding='utf-8')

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
        bad = self.source / self.locales[0] / '01-fixture.png'
        Image.new('RGB', stage.SIZE, 'black').save(bad, icc_profile=b'test-icc')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            stage.stage(self.source)
        self.assertFalse(self.target.exists())

    def test_rejects_missing_locale_file_before_write(self):
        (self.source / self.locales[-1] / '10-fixture.png').unlink()
        with self.assertRaisesRegex(ValueError, 'Unexpected/missing files'):
            stage.stage(self.source)
        self.assertFalse(self.target.exists())


if __name__ == '__main__':
    unittest.main()
