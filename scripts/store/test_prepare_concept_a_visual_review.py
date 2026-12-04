"""Synthetic review-template tests; no test here approves a real screenshot."""
import json
import unittest

import finalize_concept_a_release as final
import prepare_concept_a_visual_review as template
import stage_concept_a_release as stage
import test_stage_concept_a_release as fixture_module


class VisualReviewTemplateTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixture_module.ReleaseStageTests('test_stages_ordered_hash_identical_500_files')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.base = stage.stage(self.fixture.source)
        self.output = self.fixture.root / 'visual-review-unapproved.json'

    def test_exact_500_files_stay_not_run_and_cannot_finalize(self):
        review = template.prepare(self.fixture.source, self.output)
        self.assertEqual(len(review['locales']), 50)
        self.assertEqual(sum(len(r['files']) for r in review['locales']), 500)
        self.assertEqual(review['status'], 'NOT RUN')
        self.assertEqual(review['method'], 'NOT RUN')
        self.assertEqual(review['source_index_sha256'], self.base['source_index_sha256'])
        self.assertEqual(json.loads(self.output.read_text(encoding='utf-8')), review)
        self.assertTrue(all(file[gate] == 'NOT RUN' for row in review['locales']
                            for file in row['files'] for gate in template.GATES))
        with self.assertRaisesRegex(ValueError, 'Visual review missing'):
            final.verify_visual(review, self.base)
        with self.assertRaisesRegex(ValueError, 'Checklist must be NEW'):
            template.prepare(self.fixture.source, self.output)

    def test_tampered_release_file_fails_before_template_write(self):
        first = self.base['locales'][0]
        (stage.TARGET / first['locale'] / first['files'][0]['file']).write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, 'Staged PNG differs'):
            template.prepare(self.fixture.source, self.output)
        self.assertFalse(self.output.exists())

    def test_stale_staging_receipt_fails_before_template_write(self):
        audit = json.loads(stage.REPORT.read_text(encoding='utf-8'))
        audit['source_index_sha256'] = 'f' * 64
        stage.REPORT.write_text(json.dumps(audit), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Unchanged 50×10 staging receipt'):
            template.prepare(self.fixture.source, self.output)
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
