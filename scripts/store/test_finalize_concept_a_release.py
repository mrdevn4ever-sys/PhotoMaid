"""Synthetic finalizer regression fixtures; cannot approve real native screenshots."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import finalize_concept_a_release as final
import stage_concept_a_release as stage
import test_stage_concept_a_release as fixture_module


class FinalizeTests(unittest.TestCase):
    def setUp(self):
        # Reuse the 50×10 fake-image fixture; every test cleans up its own F: scratch.
        self.fixture = fixture_module.ReleaseStageTests('test_stages_ordered_hash_identical_500_files')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.source = self.fixture.source
        self.base = stage.stage(self.source)
        self.native = self.fixture.root / 'native'
        self.native.mkdir()
        self.concept = self.fixture.root / 'concept'
        self.concept.mkdir()
        self.python = Path('synthetic-python')
        self.review_path = self.fixture.root / 'visual-review.json'
        self.native_file = stage.REPORT.with_name('RELEASE_1_0_2_NATIVE_AUDIT.json')
        self.review_file = stage.REPORT.with_name('RELEASE_1_0_2_VISUAL_REVIEW.json')
        for item in (patch.object(final, 'NATIVE', self.native_file),
                     patch.object(final, 'REVIEW', self.review_file)):
            item.start()
            self.addCleanup(item.stop)
        self.review = {'schema': 1, 'status': 'PASS',
                       'source_index_sha256': self.base['source_index_sha256'],
                       'contact_sheet_sha256': self.base['contact_sheet_sha256'],
                       'method': 'actual final pixels reviewed full-size and search-size',
                       'locales': [
                           {'locale': row['locale'], 'status': 'PASS',
                            'files': [
                                {'file': file['file'], 'sha256': file['sha256'],
                                 'status': 'PASS', 'full_size': 'PASS',
                                 'search_size': 'PASS', 'native_ui_language': 'PASS',
                                 'not_clipped': 'PASS', 'policy_copy': 'PASS',
                                 'rtl_if_applicable': 'PASS'}
                                for file in row['files']]}
                           for row in self.base['locales']]}
        self.save_review()

    def save_review(self):
        self.review_path.write_text(json.dumps(self.review), encoding='utf-8')

    def synthetic_audit(self, source, native, concept, python, index_hash):
        return {'schema': 1, 'status': 'PASS', 'auditor_commit': 'c'*40,
                'source_index_sha256': index_hash, 'auditor_sha256': 'a'*64,
                'store_locale_count': 50, 'ui_language_count': 45,
                'png_count': 500, 'auditor_result': 'SYNTHETIC_TEST_ONLY'}

    def test_finalization_requires_full_per_file_visual_review(self):
        self.review['locales'][0]['files'][0]['not_clipped'] = 'NOT RUN'
        self.save_review()
        with self.assertRaisesRegex(ValueError, 'visual PASS'):
            final.finalize(self.source, self.native, self.concept, self.python, self.review_path)
        self.assertFalse(self.native_file.exists())
        self.assertEqual(json.loads(stage.REPORT.read_text())['status'],
                         'RENDER_INTEGRITY_PASS_AUDIT_NOT_RUN')

    def test_synthetic_finalization_writes_bound_evidence_and_report(self):
        with patch.object(final, 'run_native_auditor', side_effect=self.synthetic_audit):
            report = final.finalize(self.source, self.native, self.concept, self.python,
                                    self.review_path)
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['independent_native_pixel_audit'], 'PASS')
        self.assertEqual(report['final_visual_qa'], 'PASS')
        self.assertEqual(report['deliver_device_preflight'], 'NOT RUN')
        self.assertEqual(report['apple_upload'], 'NOT RUN')
        self.assertEqual(stage.digest(self.native_file), report['native_audit_evidence_sha256'])
        self.assertEqual(stage.digest(self.review_file), report['visual_review_evidence_sha256'])
        self.assertEqual(json.loads(stage.REPORT.read_text())['locales'][-1]['files'][-1]['visual'], 'PASS')
        with patch.object(final, 'run_native_auditor', side_effect=self.synthetic_audit):
            with self.assertRaisesRegex(ValueError, 'Unmodified staging receipt'):
                final.finalize(self.source, self.native, self.concept, self.python,
                               self.review_path)

    def test_rejects_tampered_staged_file(self):
        path = stage.TARGET / self.base['locales'][0]['locale'] / '01.png'
        path.write_bytes(b'not a PNG')
        with self.assertRaisesRegex(ValueError, 'Staged PNG differs'):
            final.finalize(self.source, self.native, self.concept, self.python, self.review_path)
        self.assertFalse(self.native_file.exists())

    def test_rejects_failed_independent_audit(self):
        with patch.object(final, 'run_native_auditor', side_effect=ValueError('audit failed')):
            with self.assertRaisesRegex(ValueError, 'audit failed'):
                final.finalize(self.source, self.native, self.concept, self.python,
                               self.review_path)
        self.assertFalse(self.native_file.exists())
        self.assertFalse(self.review_file.exists())
        self.assertEqual(json.loads(stage.REPORT.read_text())['independent_native_pixel_audit'], 'NOT RUN')

    def test_failed_second_evidence_promotion_keeps_original_receipt(self):
        original = final.os.replace
        called = []
        def fail_second(origin, target):
            called.append(target)
            if len(called) == 2:
                raise OSError('synthetic second-evidence failure')
            return original(origin, target)
        with patch.object(final, 'run_native_auditor', side_effect=self.synthetic_audit), \
             patch.object(final.os, 'replace', side_effect=fail_second):
            with self.assertRaisesRegex(OSError, 'synthetic'):
                final.finalize(self.source, self.native, self.concept, self.python,
                               self.review_path)
        self.assertFalse(self.native_file.exists())
        self.assertFalse(self.review_file.exists())
        self.assertEqual(json.loads(stage.REPORT.read_text())['status'],
                         'RENDER_INTEGRITY_PASS_AUDIT_NOT_RUN')
        self.assertFalse(list(stage.REPORT.parent.glob('.galeriq-final-*')))


if __name__ == '__main__':
    unittest.main()
