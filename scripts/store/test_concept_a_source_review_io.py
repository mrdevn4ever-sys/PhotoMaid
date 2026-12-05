#!/usr/bin/env python
"""Real JSON-I/O synthetic parser controls, never native or actual visual approval.

One-pixel images, fake API records and explicit synthetic notes exist only in
TemporaryDirectory fixtures. No actual native capture directory is used.
"""
import copy
import hashlib
import json
from pathlib import Path
import unittest
import test_concept_a_source_review as fixtures
renderer = fixtures.renderer
auditor = fixtures.auditor
OBSERVED = []
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

class RealIOControls(unittest.TestCase):
    def control(self, label, mutate=None, expected=True, language='de', raw_edit=None, disk_edit=None):
        fixture = fixtures.StrictSourceReview('test_complete_typed_synthetic_control')
        fixture.setUp()
        try:
            root = fixture.root
            review = copy.deepcopy(fixture.review)
            run = copy.deepcopy(fixture.run)
            response = copy.deepcopy(fixture.response)
            jobs = copy.deepcopy(fixture.jobs)
            native = copy.deepcopy(fixture.native)
            # Match the actual same-immutable-state PNG AND AX contract.
            trash_ax = root / 'screenshots/concept-a-trash.txt'
            detail_ax = root / 'screenshots/concept-a-trash-detail.txt'
            detail_ax.write_bytes(trash_ax.read_bytes())
            review['findings'][4]['ax_sha256'] = sha(detail_ax)
            jobs['jobs'][0]['id'] = 10
            jobs['jobs'][0]['steps'][0]['status'] = 'completed'
            run['language'] = language
            review['ui_language'] = language
            review['image3_variant'] = renderer.three_b.variant(language)
            if language == 'en':
                old = 'screenshots/concept-a-trash-detail.png'
                new = 'screenshots/concept-a-delete-confirm.png'
                from PIL import Image
                Image.new('RGB', (1, 1), (101, 102, 103)).save(root / new)
                ax = str(Path(new).with_suffix('.txt')).replace('\\', '/')
                (root / ax).write_text('SYNTHETIC parser-only English confirmation AX', encoding='utf-8')
                del native[old]
                native[new] = sha(root / new)
                review['findings'][4].update(file=new, source_sha256=native[new], ax_file=ax, ax_sha256=sha(root / ax))
            review['source_sha256'] = native.copy()
            expected_roles = {'screenshots/' + role + '.png' for role in renderer.three_b.screens(language)}
            assert set(native) == expected_roles and len(native) == 12
            assert len(set(native.values())) == (12 if language == 'en' else 11)
            renderer.three_b.duplicate_sources([{'file': f, 'sha256': h} for f, h in native.items()], language)
            if mutate:
                mutate(review, response, jobs)
            text = json.dumps(review, ensure_ascii=False)
            if raw_edit:
                text = raw_edit(text)
            for filename, value in (('native-run-attempt.json', response), ('native-run-jobs.json', jobs)):
                (root / filename).write_text(json.dumps(value), encoding='utf-8')
            (root / 'source-visual-review.json').write_text(text, encoding='utf-8')
            if disk_edit:
                disk_edit(root, review)
            for name, callback in (
                ('renderer', lambda: renderer.checked_source_review(root, run, {f: {'sha256': h} for f, h in native.items()})),
                ('auditor', lambda: auditor.independent_run_review(root, {'run': run, 'image3_variant': renderer.three_b.variant(language)}, native)),
            ):
                with self.subTest(case=label, consumer=name):
                    record = {'case': label, 'language': language, 'consumer': name, 'expected_accept': expected}
                    try:
                        value = callback()
                        record.update(accepted=True, returned_exact_hashes=value == {
                            n: sha(root / n) for n in ('native-run-attempt.json', 'native-run-jobs.json', 'source-visual-review.json')})
                    except Exception as error:
                        record.update(accepted=False, exception=type(error).__name__, message=str(error))
                    record['expectation_met'] = record['accepted'] is expected
                    OBSERVED.append(record)
                    self.assertEqual(record['accepted'], expected, record)
                    if expected:
                        self.assertTrue(record['returned_exact_hashes'])
        finally:
            fixture.doCleanups()

    def test_real_io_positive_all_45_ui_languages(self):
        languages = sorted({v['language'] for v in renderer.locale_map.LOCALES.values()})
        self.assertEqual(len(languages), 45)
        for language in languages:
            self.control('positive-real-io-' + language, language=language)

    def test_wrong_review_bindings_rejected(self):
        for key, wrong in (
            ('schema', 999), ('schema', 1), ('schema', None), ('schema', '2'),
            ('status', 'NOT RUN'), ('ui_language', 'en'), ('run_id', '2'),
            ('run_attempt', '2'), ('commit', 'b'*40),
            ('image3_variant', 'r5-english-ios-dialog'), ('method', 'NOT RUN'),
            ('reviewer', ''), ('reviewed_at', 'not-a-date'),
            ('reviewed_at', '2000-01-01T00:00:00'), ('source_sha256', {}),
        ):
            self.control('wrong-review-' + key + '-' + repr(wrong),
                         lambda v, a, j, k=key, w=wrong: v.update({k: w}), expected=False)

    def test_missing_top_level_fields_rejected(self):
        for key in ('schema', 'status', 'run_id', 'run_attempt', 'commit', 'ui_language',
                    'image3_variant', 'source_sha256', 'method', 'reviewer', 'reviewed_at', 'findings'):
            self.control('missing-' + key, lambda v, a, j, k=key: v.pop(k), expected=False)

    def test_wrong_attempt_response_rejected(self):
        for key, wrong in (
            ('id', 2), ('id', True), ('id', '1'), ('run_attempt', 2),
            ('run_attempt', True), ('run_attempt', 1.0), ('run_attempt', '1'),
            ('head_sha', 'b'*40), ('head_branch', 'wrong'), ('event', 'push'),
            ('status', 'in_progress'), ('conclusion', 'failure'), ('path', 'wrong.yml'),
        ):
            self.control('wrong-attempt-response-' + key + '-' + repr(wrong),
                         lambda v, a, j, k=key, w=wrong: a.update({k: w}), expected=False)

    def test_wrong_jobs_bindings_rejected(self):
        for key, wrong in (('run_id', 2), ('run_attempt', 2), ('head_sha', 'b'*40),
                           ('status', 'in_progress'), ('conclusion', 'failure'),
                           ('runner_name', ''), ('name', 'No native shard')):
            self.control('wrong-job-' + key,
                         lambda v, a, j, k=key, w=wrong: j['jobs'][0].update({k: w}), expected=False)
        self.control('incomplete-jobs', lambda v, a, j: j.update(total_count=2), expected=False)
        self.control('missing-native-step', lambda v, a, j: j['jobs'][0].update(steps=[]), expected=False)
        self.control('failed-native-step', lambda v, a, j: j['jobs'][0]['steps'][0].update(conclusion='failure'), expected=False)

    def test_source_row_coverage_rejected(self):
        self.control('null-findings', lambda v, a, j: v.update(findings=None), expected=False)
        self.control('null-rows', lambda v, a, j: v.update(findings=[None]*12), expected=False)
        self.control('missing-source-row', lambda v, a, j: v['findings'].pop(), expected=False)
        self.control('duplicate-source-role', lambda v, a, j: v['findings'].__setitem__(1, copy.deepcopy(v['findings'][0])), expected=False)
        self.control('unknown-source-role', lambda v, a, j: v['findings'][0].update(file='screenshots/unknown.png'), expected=False)
        for key, wrong in (('source_sha256', 'f'*64), ('ax_file', 'screenshots/concept-a-games.txt'),
                           ('ax_sha256', 'f'*64), ('ax_file', '../outside.txt')):
            self.control('wrong-row-' + key + '-' + wrong,
                         lambda v, a, j, k=key, w=wrong: v['findings'][0].update({k: w}), expected=False)

    def test_each_not_run_decision_rejected(self):
        for gate in ('full_size', 'search_size', 'native_language', 'layout', 'nested_media', 'visible_copy'):
            self.control('not-run-' + gate,
                         lambda v, a, j, g=gate: v['findings'][0].update({g: 'NOT RUN'}), expected=False)

    def test_changed_actual_png_and_ax_rejected(self):
        self.control('changed-png', expected=False, disk_edit=lambda root, v:
                     (root / v['findings'][0]['file']).write_bytes(b'SYNTHETIC CHANGED PNG'))
        self.control('changed-ax', expected=False, disk_edit=lambda root, v:
                     (root / v['findings'][0]['ax_file']).write_bytes(b'SYNTHETIC CHANGED AX'))
        self.control('missing-ax', expected=False, disk_edit=lambda root, v:
                     (root / v['findings'][0]['ax_file']).unlink())

    def test_duplicate_json_decisions_status_and_schema_rejected(self):
        for field, first, second in (
            ('full_size', '"NOT RUN"', '"PASS"'),
            ('status', '"NOT RUN"', '"PASS"'),
            ('schema', '999', '2'),
        ):
            token = json.dumps(field) + ': ' + second
            replacement = json.dumps(field) + ': ' + first + ', ' + token
            self.control('duplicate-json-key-' + field, expected=False,
                         raw_edit=lambda text, a=token, b=replacement: text.replace(a, b, 1))

    def test_jobs_attempt_must_be_api_integer(self):
        for wrong in (True, 1.0):
            self.control('malformed-job-attempt-' + repr(wrong),
                         lambda v, a, j, w=wrong: j['jobs'][0].update(run_attempt=w), expected=False)

    def test_duplicate_job_id_cannot_prove_complete_inventory(self):
        def duplicate(v, a, j):
            j['jobs'].append(copy.deepcopy(j['jobs'][0]))
            j['total_count'] = 2
        self.control('duplicate-job-id', duplicate, expected=False)


    def test_exact_review_schema_integer(self):
        self.control('schema-float-not-api-integer', lambda v,a,j: v.update(schema=2.0), expected=False)

    def test_job_ids_are_positive_unique_api_integers(self):
        for value in (None, True, False, 10.0, '10', 0, -10):
            self.control('invalid-job-id-' + repr(value),
                         lambda v,a,j,w=value: j['jobs'][0].update(id=w), expected=False)

    def test_job_rows_and_attempt_types(self):
        for value in (None, True, 10, 'not-an-object'):
            self.control('non-object-job-' + repr(value),
                         lambda v,a,j,w=value: j['jobs'].__setitem__(0,w), expected=False)
        for value in ('1', 0, -1, None):
            self.control('invalid-job-attempt-' + repr(value),
                         lambda v,a,j,w=value: j['jobs'][0].update(run_attempt=w), expected=False)

    def test_native_capture_step_must_be_completed_and_unique(self):
        self.control('native-step-running', lambda v,a,j: j['jobs'][0]['steps'][0].update(status='in_progress'), expected=False)
        self.control('duplicate-native-step', lambda v,a,j: j['jobs'][0]['steps'].append(copy.deepcopy(j['jobs'][0]['steps'][0])), expected=False)

    def test_api_json_duplicate_keys(self):
        for filename,key,good,bad in (('native-run-attempt.json','run_attempt','1','2'),
                                     ('native-run-jobs.json','total_count','1','2')):
            def change(root,review,f=filename,k=key,g=good,b=bad):
                path=root/f
                token=json.dumps(k)+': '+g
                replacement=json.dumps(k)+': '+b+', '+token
                text=path.read_text(encoding='utf-8')
                assert token in text
                path.write_text(text.replace(token,replacement,1),encoding='utf-8')
            self.control('duplicate-api-key-'+key,expected=False,disk_edit=change)

    def test_non_json_constants_cannot_hide_in_receipts(self):
        for literal in ('NaN','Infinity','-Infinity'):
            self.control('non-JSON-constant-'+literal, expected=False,
                         raw_edit=lambda text,t=literal: text[:-1]+', "unreviewed": '+t+'}')


if __name__ == "__main__":
    unittest.main(verbosity=2)
