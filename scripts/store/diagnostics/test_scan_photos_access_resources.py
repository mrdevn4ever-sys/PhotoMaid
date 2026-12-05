"""Synthetic scanner controls only; no native resource or permission PASS."""
from pathlib import Path
import hashlib
import json
import os
import plistlib
import re
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import scan_photos_access_resources as scan

OUT=Path(os.environ.get('GALERIQ_CONCEPT_A_EVIDENCE_ROOT','F:/HermesOutput/GaleriQ/ConceptA-3b-50'))
SCRATCH=Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH') or os.environ.get('TMPDIR') or tempfile.gettempdir())/'galeriq-resource-tests'
SCRATCH.mkdir(exist_ok=True)
os.environ.update({'TMPDIR':str(SCRATCH),'TEMP':str(SCRATCH),'TMP':str(SCRATCH)})
ANCHORS={'ar':'AR-EXACT-SYNTHETIC-FULL','ja':'JA-EXACT-SYNTHETIC-FULL'}


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='resource-test-',dir=SCRATCH)
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/'System/Library').mkdir(parents=True)

    def put(self,relative,value):
        path=self.root/'System/Library'/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(plistlib.dumps(value,fmt=plistlib.FMT_BINARY))

    def lproj(self,prefix='Frameworks/Synthetic.framework'):
        for lang,label in {**ANCHORS,'en':'EN-SYNTHETIC-FULL','de':'DE-SYNTHETIC-FULL'}.items():
            self.put(prefix+'/'+lang+'.lproj/Localizable.strings',{'synthetic.key':label})

    def test_lproj_exact_semantic_key_group(self):
        self.lproj()
        result=scan.discover(self.root,ANCHORS)
        self.assertEqual(result['status'],'RESOURCE_GROUP_DISCOVERED')
        self.assertEqual(result['distinct_complete_groups'],1)
        self.assertEqual({r['resource_locale'] for r in result['groups'][0]['actual_resource_values']},{'ar','ja','de','en'})
        self.assertFalse(result['capture_use_authorized'])
        self.assertEqual(result['native_permission_ax'],'NOT RUN')

    def test_loctable_exact_locale_key_group(self):
        self.put('PrivateFrameworks/Synthetic.framework/Localizable.loctable',{
            lang:{'synthetic.key':label} for lang,label in {**ANCHORS,'he':'HE-SYNTHETIC-FULL'}.items()})
        result=scan.discover(self.root,ANCHORS)
        self.assertEqual(result['distinct_complete_groups'],1)
        self.assertEqual(len(result['groups'][0]['actual_resource_values']),3)

    def test_different_semantic_keys_do_not_bind(self):
        self.put('Frameworks/Synthetic.framework/ar.lproj/Localizable.strings',{'key.ar':ANCHORS['ar']})
        self.put('Frameworks/Synthetic.framework/ja.lproj/Localizable.strings',{'key.ja':ANCHORS['ja']})
        self.assertEqual(scan.discover(self.root,ANCHORS)['status'],'NOT_DISCOVERED')

    def test_two_candidate_bundles_are_ambiguous(self):
        self.lproj('Frameworks/One.framework')
        self.lproj('Frameworks/Two.framework')
        result=scan.discover(self.root,ANCHORS)
        self.assertEqual(result['status'],'NOT_DISCOVERED')
        self.assertEqual(result['distinct_complete_groups'],2)

    def test_missing_locale_anchor_is_rejected(self):
        self.put('Frameworks/Synthetic.framework/ar.lproj/Localizable.strings',{'synthetic.key':ANCHORS['ar']})
        self.assertEqual(scan.discover(self.root,ANCHORS)['status'],'NOT_DISCOVERED')

    def test_substring_and_changed_text_cannot_match(self):
        for lang,label in ANCHORS.items():
            self.put('Frameworks/Synthetic.framework/'+lang+'.lproj/Localizable.strings',{'synthetic.key':'prefix '+label})
        self.assertEqual(scan.discover(self.root,ANCHORS)['status'],'NOT_DISCOVERED')

    def test_ambiguous_locale_container_is_not_repaired(self):
        for lang,label in ANCHORS.items():
            self.put('Frameworks/Synthetic.framework/'+lang+'.lproj/Localizable.loctable',{lang:{'key':label}})
        self.assertEqual(scan.discover(self.root,ANCHORS)['status'],'NOT_DISCOVERED')

    def test_single_or_identical_anchor_is_rejected(self):
        for anchors in ({'ar':ANCHORS['ar']},{'ar':'same','ja':'same'},[]):
            with self.assertRaises(ValueError):
                scan.discover(self.root,anchors)

    def test_malformed_xml_is_reported_and_never_claims_unique_complete_map(self):
        self.lproj()
        broken=self.root/'System/Library/Frameworks/Broken.framework/xx.lproj/Broken.strings'
        broken.parent.mkdir(parents=True)
        broken.write_bytes(b'<?xml version="1.0"?><plist><dict><key>broken</key>')
        with patch.object(scan.subprocess,'run',return_value=SimpleNamespace(returncode=1,stdout=b'')):
            result=scan.discover(self.root,ANCHORS)
        self.assertEqual(result['status'],'RESOURCE_GROUP_PARTIAL')
        self.assertEqual(result['distinct_complete_groups'],1)
        self.assertFalse(result['resource_scan_complete'])
        self.assertFalse(result['resource_map_uniquely_bound'])
        self.assertFalse(result['capture_use_authorized'])
        self.assertEqual(len(result['parse_errors']),1)

    def test_valid_openstep_uses_duplicate_aware_actual_plutil_protocol(self):
        self.lproj()
        extra=self.root/'System/Library/Frameworks/Extra.framework/en.lproj/Extra.strings'
        extra.parent.mkdir(parents=True)
        extra.write_bytes(b'/* SYNTHETIC unit resource */ "unrelated.key" = "UNIT ONLY";')
        with patch.object(scan.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout=b'{"unrelated.key":"UNIT ONLY"}')) as called:
            result=scan.discover(self.root,ANCHORS)
        self.assertTrue(called.called)
        self.assertEqual(result['status'],'RESOURCE_GROUP_DISCOVERED')
        self.assertTrue(result['resource_scan_complete'])
        self.assertTrue(result['resource_map_uniquely_bound'])
        self.assertFalse(result['capture_use_authorized'])

    def test_second_pass_parse_error_is_not_silently_omitted(self):
        self.lproj()
        real=scan.snapshot
        visits={}
        def changed(path):
            visits[path]=visits.get(path,0)+1
            if visits[path]==2 and 'de.lproj' in str(path):
                raise ValueError('SYNTHETIC second-pass unreadable resource')
            return real(path)
        with patch.object(scan,'snapshot',side_effect=changed):
            result=scan.discover(self.root,ANCHORS)
        self.assertEqual(result['status'],'RESOURCE_GROUP_PARTIAL')
        self.assertFalse(result['resource_map_uniquely_bound'])
        self.assertEqual(result['parse_errors'][0]['phase'],'candidate-values')

    def test_actual_resource_copy_is_hash_bound_and_no_overwrite(self):
        self.lproj()
        report=scan.discover(self.root,ANCHORS)
        output=self.root/'retained'
        binding=scan.retain_resources(report,self.root,output)
        manifest=json.loads((output/'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(binding['file_count'],4)
        self.assertEqual(binding['manifest_sha256'],scan.sha(output/'manifest.json'))
        for row in manifest['files']:
            self.assertEqual((self.root/row['file']).read_bytes(),(output/row['file']).read_bytes())
            self.assertEqual(row['sha256'],scan.sha(output/row['file']))
        with self.assertRaises(ValueError):
            scan.retain_resources(report,self.root,output)

    def test_changed_resource_is_rejected_but_other_readable_evidence_retained(self):
        self.lproj()
        report=scan.discover(self.root,ANCHORS)
        first=report['groups'][0]['actual_resource_values'][0]
        (self.root/first['resource']).write_bytes(b'SYNTHETIC CHANGED RESOURCE')
        output=self.root/'rejected'
        result=scan.retain_resources(report,self.root,output)
        manifest=json.loads((output/'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(result['status'],'PARTIAL')
        self.assertEqual(result['file_count'],3)
        self.assertEqual(manifest['unavailable'][0]['resource'],first['resource'])
        self.assertFalse((output/first['resource']).exists())
        self.assertFalse(manifest['capture_use_authorized'])

    def test_retention_rejects_resource_rows_mistaken_for_groups(self):
        self.lproj()
        report = scan.discover(self.root, ANCHORS)
        report['groups'] = report['groups'][0]['actual_resource_values']
        report['anchor_hit_groups'] = []
        output = self.root / 'wrong-shape'
        with self.assertRaisesRegex(ValueError, 'group shape'):
            scan.retain_resources(report, self.root, output)
        self.assertFalse(output.exists())

    def test_retention_rejects_malformed_containers_before_writing(self):
        from copy import deepcopy
        self.lproj()
        original = scan.discover(self.root, ANCHORS)
        for key in ('groups', 'anchor_hit_groups', 'parse_errors'):
            for value in (None, {}, 'not-an-array', [None]):
                report = deepcopy(original)
                report[key] = value
                output = self.root / 'malformed'
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    scan.retain_resources(report, self.root, output)
                self.assertFalse(output.exists())

    def test_retention_rejects_bad_rows_bindings_and_hashes(self):
        from copy import deepcopy
        self.lproj()
        original = scan.discover(self.root, ANCHORS)
        mutations = [
            lambda r: r['groups'][0].update(actual_resource_values={}),
            lambda r: r['groups'][0].update(actual_resource_values=[None]),
            lambda r: r['groups'][0].update(anchor_bindings=[]),
            lambda r: r['groups'][0].update(anchor_bindings={'ar': {}}),
            lambda r: r['groups'][0]['actual_resource_values'][0].update(resource=7),
            lambda r: r['groups'][0]['actual_resource_values'][0].update(resource_sha256='A' * 64),
            lambda r: r['groups'][0]['actual_resource_values'][0].pop('resource_sha256'),
        ]
        for mutation in mutations:
            report = deepcopy(original)
            mutation(report)
            output = self.root / 'bad-row'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                scan.retain_resources(report, self.root, output)
            self.assertFalse(output.exists())

    def test_empty_retention_is_not_complete_evidence(self):
        report = {'groups': [], 'anchor_hit_groups': [], 'parse_errors': []}
        output = self.root / 'empty'
        with self.assertRaisesRegex(ValueError, 'No actual resource'):
            scan.retain_resources(report, self.root, output)
        self.assertFalse(output.exists())

    def test_resource_path_escape_rejected(self):
        self.lproj()
        report=scan.discover(self.root,ANCHORS)
        report['groups'][0]['actual_resource_values'][0]['resource']='../outside.strings'
        with self.assertRaises(ValueError):
            scan.retain_resources(report,self.root,self.root/'rejected')


def actual_retained_anchor_bindings():
    rows=[]
    anchors={}
    for language,wanted in (('ar','السماح بالوصول الكامل'),('ja','フルアクセスを許可')):
        path=OUT/'run-47370845977/attempt-1/native-artifact'/language/'localized-photo-access-before.txt'
        raw=path.read_bytes()
        lines=raw.decode('utf-8').split('Path to element:',1)[0].splitlines()
        matches=[(index,line) for index,line in enumerate(lines,1) if line.lstrip().startswith('Button,') and
            re.search(r"\blabel: '"+re.escape(wanted)+"'",line)]
        assert len(matches)==1
        index,line=matches[0]
        anchors[language]=wanted
        rows.append({'language':language,'exact_native_label':wanted,'actual_ax':str(path),
            'actual_ax_sha256':hashlib.sha256(raw).hexdigest(),'line':index,'actual_ax_line':line,
            'source_run':'47370845977','source_attempt':'1',
            'source_commit':'d4ea88301f5bd61412d5c5331b9fe997d38ace67',
            'scope':'Observed setup permission label only; failed overall attempt never a final image source'})
    return anchors,rows


if __name__=='__main__':
    unittest.main(verbosity=2)
