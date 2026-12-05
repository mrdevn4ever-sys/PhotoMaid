#!/usr/bin/env python
"""Source-review schema controls, never native/visual approval.

Tiny synthetic PNG/AX files exist ONLY inside disposable unit-test folders.
Synthetic PASS strings test parser shapes, not inspected app UI. No source
review sidecar is ever written into an actual capture root.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parent))
import render_concept_a_localized_1320 as renderer
import audit_concept_a_localized_1320 as auditor
REAL_BOUND_FILE = renderer.bound_file
NAMES = ('concept-a-swipe','concept-a-large-files','concept-a-duplicates',
    'concept-a-trash','concept-a-trash-detail','concept-a-vault','concept-a-later',
    'concept-a-v4-months','concept-a-v4-smart-review','concept-a-collage',
    'concept-a-editor','concept-a-games')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class StrictSourceReview(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix='galeriq-review-unit-',dir=os.environ.get('TMPDIR'))
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/'screenshots').mkdir()
        self.run={'run_id':'1','run_attempt':'1','commit':'a'*40,'branch':renderer.BRANCH,'language':'de'}
        self.native={}
        self.findings=[]
        for index,name in enumerate(NAMES):
            file='screenshots/'+name+'.png'
            # Deliberately NOT a real native-sized screenshot.
            color=3 if name=='concept-a-trash-detail' else index
            Image.new('RGB',(1,1),(color,2*color,3*color)).save(self.root/file)
            ax=str(Path(file).with_suffix('.txt')).replace('\\','/')
            (self.root/ax).write_text('SYNTHETIC UNIT AX ONLY '+name,encoding='utf-8')
            value=sha(self.root/file)
            self.native[file]=value
            self.findings.append({'file':file,'source_sha256':value,'ax_file':ax,'ax_sha256':sha(self.root/ax),
                'full_size':'PASS','search_size':'PASS','native_language':'PASS','layout':'PASS',
                'nested_media':'PASS','visible_copy':'PASS',
                'full_size_notes':'SYNTHETIC IN-MEMORY UNIT ONLY; this is not an image inspection.',
                'search_size_notes':'SYNTHETIC IN-MEMORY UNIT ONLY; no visual approval is conferred.'})
        (self.root/self.findings[4]['ax_file']).write_bytes((self.root/self.findings[3]['ax_file']).read_bytes())
        self.findings[4]['ax_sha256']=sha(self.root/self.findings[4]['ax_file'])
        self.review={'schema':2,'status':'PASS','run_id':'1','run_attempt':'1','commit':'a'*40,
            'ui_language':'de','image3_variant':'3b-native-app-trash-no-dialog','source_sha256':self.native,
            'method':'actual native pixels and saved AX reviewed; no generated UI',
            'reviewer':'SYNTHETIC-UNIT-CONTROL','reviewed_at':'2000-01-01T00:00:00+00:00','findings':self.findings}
        self.response={'id':1,'run_attempt':1,'head_sha':'a'*40,'head_branch':renderer.BRANCH,
            'event':'workflow_dispatch','status':'completed','conclusion':'success','path':'.github/workflows/app-store-refresh.yml'}
        self.jobs={'total_count':1,'jobs':[{'id':10,'run_id':1,'run_attempt':1,'head_sha':'a'*40,
            'status':'completed','conclusion':'success','name':'Native shard 1','runner_name':'SYNTHETIC-UNIT-ONLY',
            'steps':[{'status':'completed','name':'Select stable Xcode; build once, then sequentially reboot and capture each language','conclusion':'success'}]}]}

    def calls(self,review):
        values={'native-run-attempt.json':self.response,'native-run-jobs.json':self.jobs,'source-visual-review.json':review}
        def load(path):
            return values[Path(path).name]
        def bound_sha(path):
            if Path(path).name in values:
                return hashlib.sha256(json.dumps(values[Path(path).name],sort_keys=True).encode()).hexdigest()
            return sha(path)
        yield 'renderer',lambda:self.render_call(load,bound_sha)
        yield 'independent_auditor',lambda:self.audit_call(load,bound_sha)

    def render_call(self,load,bound_sha):
        def bound(root,rel):
            if rel in ('native-run-attempt.json','native-run-jobs.json','source-visual-review.json'):
                return root/rel
            return REAL_BOUND_FILE(root,rel)
        with patch.object(renderer,'checked_json',side_effect=load),patch.object(renderer,'sha',side_effect=bound_sha),patch.object(renderer,'bound_file',side_effect=bound):
            return renderer.checked_source_review(self.root,self.run,{k:{'sha256':v} for k,v in self.native.items()})

    def audit_call(self,load,bound_sha):
        proof={'run':self.run,'image3_variant':'3b-native-app-trash-no-dialog'}
        with patch.object(auditor,'load',side_effect=load),patch.object(auditor,'sha',side_effect=bound_sha):
            return auditor.independent_run_review(self.root,proof,self.native)

    def reject(self,review):
        for name,call in self.calls(review):
            with self.subTest(consumer=name):
                with self.assertRaises(ValueError):
                    call()

    def test_complete_typed_synthetic_control(self):
        for name,call in self.calls(self.review):
            with self.subTest(consumer=name):
                self.assertIsInstance(call(),dict)
        self.assertEqual(len({r['file'] for r in self.findings}),12)
        self.assertEqual(self.native['screenshots/concept-a-trash.png'],self.native['screenshots/concept-a-trash-detail.png'])

    def test_null_findings_rejected(self):
        value=deepcopy(self.review);value['findings']=[None]*12;self.reject(value)

    def test_empty_objects_rejected(self):
        value=deepcopy(self.review);value['findings']=[{}]*12;self.reject(value)

    def test_legacy_untyped_schema_rejected(self):
        value=deepcopy(self.review);value['schema']=1;self.reject(value)

    def test_exact_unique_coverage_not_just_length(self):
        for findings in (self.findings[:-1],self.findings+[self.findings[0]],[self.findings[0]]*12):
            value=deepcopy(self.review);value['findings']=deepcopy(findings);self.reject(value)

    def test_unexpected_source_rejected(self):
        value=deepcopy(self.review);value['findings'][0]['file']='screenshots/unknown.png';self.reject(value)

    def test_wrong_source_hash_rejected(self):
        value=deepcopy(self.review);value['findings'][0]['source_sha256']='f'*64;self.reject(value)

    def test_wrong_ax_path_or_hash_rejected(self):
        for field,replacement in (('ax_file',self.findings[1]['ax_file']),('ax_sha256','f'*64),('ax_file','../outside.txt')):
            value=deepcopy(self.review);value['findings'][0][field]=replacement;self.reject(value)

    def test_all_real_review_dimensions_require_pass(self):
        for field in ('full_size','search_size','native_language','layout','nested_media','visible_copy'):
            for bad in ('NOT RUN','FAIL','BLOCKED',True,None):
                value=deepcopy(self.review);value['findings'][0][field]=bad;self.reject(value)

    def test_both_notes_are_substantive_strings(self):
        for field in ('full_size_notes','search_size_notes'):
            for bad in ('','   ','x',None,[],True):
                value=deepcopy(self.review);value['findings'][0][field]=bad;self.reject(value)

    def test_ui_language_and_reviewer_bound(self):
        for field,bad in (('ui_language','en'),('reviewer',''),('reviewed_at',''),('reviewed_at','not-a-date')):
            value=deepcopy(self.review);value[field]=bad;self.reject(value)

    def test_changed_actual_native_bytes_rejected(self):
        path=self.root/self.findings[0]['file'];before=path.read_bytes()
        try:
            path.write_bytes(before+b'SYNTHETIC-MUTATION')
            self.reject(self.review)
        finally:
            path.write_bytes(before)

    def test_missing_or_changed_actual_ax_rejected(self):
        path=self.root/self.findings[0]['ax_file'];before=path.read_bytes()
        try:
            path.unlink();self.reject(self.review)
            path.write_bytes(b'SYNTHETIC-MUTATION');self.reject(self.review)
        finally:
            path.write_bytes(before)

    def test_scalar_row_rejected(self):
        for bad in (True,False,123,'PASS',[]):
            value=deepcopy(self.review);value['findings'][0]=bad;self.reject(value)

    def test_each_record_field_required(self):
        for key in self.findings[0]:
            value=deepcopy(self.review);del value['findings'][0][key];self.reject(value)


if __name__=='__main__':
    unittest.main(verbosity=2)
