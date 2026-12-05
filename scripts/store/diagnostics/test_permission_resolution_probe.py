"""Synthetic wire/source controls only; no native or permission UI acceptance."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
import yaml
from unittest import mock
import hashlib
import shutil
import subprocess
import run_permission_resolution_probe as probe

class ResolutionTests(unittest.TestCase):
    def setUp(self):
        self.scope = {'GITHUB_EVENT_NAME':'workflow_dispatch','GITHUB_REF':'refs/heads/hermes/store-concept-a-en',
            'GITHUB_WORKFLOW':'GaleriQ Concept A - localized native sources','REQUESTED_LOCALES':probe.TASK,
            'REQUESTED_DEVICES':'iphone-medium','GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'1','GITHUB_SHA':'a'*40}
        self.resource_root = '/UNIT_ONLY/RuntimeRoot'
        self.request = probe.request(self.scope,self.resource_root)
        # Deliberately bounded synthetic consumer control, not a captured map.
        self.request['targets'] = [probe.locales.resolve('ar-SA'),probe.locales.resolve('es-MX')]
        self.tables = {}
        resources = []
        self.value = {'schema':2,'status':'RESOURCE_RESOLUTION_OBSERVED','errors':[],
            'input':deepcopy(self.request),'inputSHA256':'1'*64,'arguments':['/UNIT/PermissionResolutionHost'],
            'systemVersion':'UNIT-ONLY','simulatorRoot':self.resource_root,
            'bundlePath':self.resource_root+'/'+probe.family.FAMILY.as_posix(),
            'captureUseAuthorized':False,'appleAccountAccess':False,'nativePermissionRoute':'NOT RUN',
            'effectiveFullPhotosAccess':'NOT RUN','observedAt':100.0,'processLocale':'UNIT',
            'processPreferredLanguages':['UNIT'],'availableLocalizations':['ar','es_US'],'rows':[]}
        for target, resource_locale in zip(self.request['targets'],('ar','es_US')):
            path = probe.family.FAMILY.as_posix()+'/'+resource_locale+'.lproj/Localizable.strings'
            self.tables[path] = {key:'SYNTHETIC '+key for key in probe.KEYS}
            resources.append({'resource':path,'resource_sha256':'2'*64})
            for mode in probe.MODES:
                self.value['rows'].append({'target':deepcopy(target),'mode':mode,
                    'preferences':[target['language'] if mode=='language-only' else 'UNIT-REGIONAL-PREFERENCE'],
                    'preferredLocalizations':[resource_locale],'selectedLocalization':resource_locale,
                    'resourcePath':self.resource_root+'/'+path,'resourceSHA256':'2'*64,'values':dict(self.tables[path])})
        self.inventory = {'exact_family_semantically_bound':True,'scoped_scan_complete':True,'resource_files':resources}

    def inspect(self,value=None,expected=None,inventory=None,tables=None):
        return probe.inspect_native(self.value if value is None else value,
            self.request if expected is None else expected,'1'*64,
            self.inventory if inventory is None else inventory,self.tables if tables is None else tables,'UNIT-ONLY',99)

    def test_exact_scope_and_actual_50_store_request(self):
        self.assertEqual(probe.require_scope(self.scope),self.scope)
        request = probe.request(self.scope,self.resource_root)
        self.assertEqual(len(request['targets']),50)
        self.assertEqual(len({r['language'] for r in request['targets']}),45)
        self.assertEqual({r['store_locale'] for r in request['targets']},set(probe.locales.LOCALES))
        self.assertFalse(request['capture_use_authorized'])

    def test_standalone_build_has_no_testing_only_coverage_flag(self):
        work=Path('UNIT_ONLY');derived=work/'derived'
        args=probe.standalone_build_arguments(work,derived)
        self.assertEqual(args,('xcodebuild','-project',work/'PermissionResourceResolution.xcodeproj',
            '-scheme','PermissionResolutionHost','-configuration','Debug','-destination',
            'generic/platform=iOS Simulator','-derivedDataPath',derived,'CODE_SIGNING_ALLOWED=YES',
            'CODE_SIGN_IDENTITY=-','CODE_SIGNING_REQUIRED=YES','build'))
        for forbidden in ('-enableCodeCoverage','test','test-without-building','archive','-allowProvisioningUpdates'):
            self.assertNotIn(forbidden,args)

    def test_simulator_root_binding_rejects_host_and_changed_runtime(self):
        for key,bad in (('schema',1),('simulatorRoot','/System'),('simulatorRoot','/OTHER/RuntimeRoot'),
                        ('bundlePath','/'+probe.family.FAMILY.as_posix())):
            value=deepcopy(self.value);value[key]=bad
            with self.subTest(key=key),self.assertRaises(ValueError):self.inspect(value)
        value=deepcopy(self.value)
        value['rows'][0]['resourcePath']='/'+probe.family.FAMILY.as_posix()+'/ar.lproj/Localizable.strings'
        with self.assertRaisesRegex(ValueError,'bound runtime'):self.inspect(value)
        for bad in ('/System','relative/RuntimeRoot','/Users/../RuntimeRoot',True):
            with self.subTest(root=bad),self.assertRaises(ValueError):probe.request(self.scope,bad)

    def test_noncanonical_or_other_task_scope_rejected(self):
        for key,bad in (('REQUESTED_LOCALES','de-DE'),('GITHUB_EVENT_NAME','workflow_call'),
            ('GITHUB_REF','refs/heads/main'),('GITHUB_RUN_ID','01'),('GITHUB_RUN_ATTEMPT',True),
            ('GITHUB_SHA','short'),('GITHUB_WORKFLOW','iOS CI'),('REQUESTED_DEVICES','all')):
            value = {**self.scope,key:bad}
            with self.subTest(key=key),self.assertRaises(ValueError):probe.require_scope(value)

    def test_synthetic_consumer_does_not_promote_native_permissions(self):
        result = self.inspect()
        self.assertEqual(result['observations'],4)
        self.assertEqual(result['native_permission_route'],'NOT RUN')
        self.assertFalse(result['capture_use_authorized'])

    def test_missing_and_duplicate_native_store_mode_rejected(self):
        for change in ('missing','duplicate'):
            value = deepcopy(self.value)
            if change=='missing':value['rows'].pop()
            else:value['rows'][-1]=deepcopy(value['rows'][0])
            with self.subTest(change=change),self.assertRaises(ValueError):self.inspect(value)

    def test_native_source_pins_and_no_override_arguments(self):
        mutations = [('schema',True),('inputSHA256','0'*64),('systemVersion','other'),
            ('arguments',['/UNIT/PermissionResolutionHost','-AppleLocale','ar_SA']),
            ('captureUseAuthorized',True),('appleAccountAccess',1),('nativePermissionRoute','PASS'),
            ('effectiveFullPhotosAccess','PASS'),('observedAt',True),('observedAt',float('nan')),
            ('observedAt',98.9),('errors',[{'error':'SYNTHETIC partial'}])]
        for key,bad in mutations:
            value = deepcopy(self.value);value[key]=bad
            with self.subTest(key=key,bad=bad),self.assertRaises(ValueError):self.inspect(value)

    def test_request_target_and_boolean_types_are_exact(self):
        for mutate in (lambda v:v['input'].update(attempt='2'),
                       lambda v:v['rows'][0]['target'].update(rtl=1),
                       lambda v:v['rows'][0]['target'].update(language='en')):
            value = deepcopy(self.value);mutate(value)
            with self.assertRaises(ValueError):self.inspect(value)

    def test_selected_resource_bytes_and_photos_semantics_rejected_on_change(self):
        mutations = [('resourceSHA256','3'*64),('resourcePath','/System/Library/not-the-family.strings'),
            ('selectedLocalization','en'),('preferences',['en']),('preferredLocalizations',['unknown'])]
        for key,bad in mutations:
            value = deepcopy(self.value);value['rows'][0][key]=bad
            with self.subTest(key=key),self.assertRaises(ValueError):self.inspect(value)
        for key in probe.KEYS:
            value = deepcopy(self.value);value['rows'][0]['values'][key]='not the actual raw value'
            with self.subTest(key=key),self.assertRaises(ValueError):self.inspect(value)
        value = deepcopy(self.value)
        value['rows'][2]['values'][probe.family.INITIAL]=value['rows'][2]['values'][probe.family.REMINDER]
        with self.assertRaisesRegex(ValueError,'raw bytes'):self.inspect(value)

    def test_partial_mounted_inventory_cannot_support_native_hash_binding(self):
        for key in ('exact_family_semantically_bound','scoped_scan_complete'):
            inventory={**self.inventory,key:False}
            with self.subTest(key=key),self.assertRaises(ValueError):self.inspect(inventory=inventory)
        tables=dict(self.tables);tables.pop(next(iter(tables)))
        with self.assertRaisesRegex(ValueError,'coverage'):self.inspect(tables=tables)

    def test_actual_json_shape_and_duplicate_source_keys(self):
        root=Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH',os.environ.get('TMPDIR',tempfile.gettempdir())))
        with tempfile.TemporaryDirectory(prefix='resolution-wire-',dir=root) as folder:
            path=Path(folder)/'wire.json';path.write_text(json.dumps(self.value),encoding='utf-8')
            self.assertEqual(probe.load(path),self.value)
            path.write_text('{"schema":1,"schema":2}',encoding='utf-8')
            with self.assertRaises(ValueError):probe.load(path)
            path.write_text('{"schema":NaN}',encoding='utf-8')
            with self.assertRaises(ValueError):probe.load(path)

    def test_workflow_task_is_exclusive_and_non_apple(self):
        workflow=yaml.load((probe.ROOT/'.github/workflows/app-store-refresh.yml').read_text(encoding='utf-8'),Loader=yaml.BaseLoader)
        jobs=workflow['jobs'];job=jobs[probe.TASK]
        self.assertEqual(job['if'],"inputs.locales == 'permission-resolution'")
        self.assertEqual(job['needs'],'permission-resolution-guard')
        self.assertIn("inputs.locales != 'permission-resolution'",jobs['plan']['if'])
        self.assertEqual(job['permissions'],{'contents':'read'})
        self.assertEqual(job['steps'][-1]['if'],'always()')
        self.assertEqual(job['runs-on'],'macos-26')
        self.assertNotIn('secrets.',str(job))
        self.assertNotIn('fastlane',str(job))
        self.assertNotIn('testflight',str(job))
        self.assertEqual(set(workflow['on']),{'workflow_dispatch','workflow_call'})
        guard=jobs['permission-resolution-guard']['steps'][0]['run']
        for pin in ('workflow_dispatch','refs/heads/hermes/store-concept-a-en','iphone-medium','permission-resolution'):
            self.assertIn(pin,guard)

    def test_failure_documents_retained_before_cleanup_even_if_launch_times_out(self):
        root=Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH',os.environ.get('TMPDIR',tempfile.gettempdir())))
        for case in ('launch-timeout-after-publication','outer-native-error'):
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix='resolution-failure-',dir=root) as folder:
                temp=Path(folder);container=temp/'native-container';documents=container/'Documents';documents.mkdir(parents=True)
                raw_name='resource-resolution.json' if case.startswith('launch-timeout') else 'resource-resolution-error.json'
                raw_bytes=(json.dumps({'synthetic_only':True,'case':case})+'\n').encode()
                output=temp/probe.TASK;cleanup=[]
                def command(*args,**kwargs):
                    args=list(map(str,args))
                    if args[:4]==['xcrun','simctl','list','runtimes']:text='{"runtimes":[]}'
                    elif args[0]=='xcodebuild':
                        self.assertNotIn('-enableCodeCoverage',args)
                        self.assertEqual(args[-1],'build')
                        derived=Path(args[args.index('-derivedDataPath')+1])
                        (derived/'Build/Products/Debug-iphonesimulator/PermissionResolutionHost.app').mkdir(parents=True)
                        text='SYNTHETIC build control'
                    elif args[:3]==['xcrun','simctl','create']:text='11111111-1111-1111-1111-111111111111'
                    elif args[:3]==['xcrun','simctl','get_app_container']:text=str(container)
                    elif args[:3]==['xcrun','simctl','launch']:
                        (documents/raw_name).write_bytes(raw_bytes)
                        if case.startswith('launch-timeout'):raise subprocess.TimeoutExpired(args,180)
                        text='synthetic launch control'
                    elif args[:3]==['xcrun','simctl','delete']:
                        # If harvesting were moved after delete, this assertion
                        # and the final hash check would both fail.
                        self.assertEqual((output/'raw-native-Documents'/raw_name).read_bytes(),raw_bytes)
                        cleanup.append('delete');shutil.rmtree(documents);text='synthetic cleanup'
                    else:text='synthetic command control'
                    if kwargs.get('log'):Path(kwargs['log']).write_text(text,encoding='utf-8')
                    return subprocess.CompletedProcess(args,0,text,'')
                original_load=probe.load
                def load(path):
                    if Path(path).name.startswith('observed-photos-access-label'):return {}
                    return original_load(path)
                def git_output(args,**kwargs):return self.scope['GITHUB_SHA']+'\n' if args[1]=='rev-parse' else ''
                with mock.patch.dict(os.environ,{**self.scope,'RUNNER_TEMP':str(temp)},clear=False), \
                    mock.patch.object(probe.command_base,'command',side_effect=command), \
                    mock.patch.object(probe.family.broad,'select_runtime',return_value={'bundlePath':'/UNIT_ONLY/runtime','version':'UNIT-ONLY'}), \
                    mock.patch.object(probe.family.broad,'validate_label_provenance',return_value=None), \
                    mock.patch.object(probe.family,'inventory',return_value={'exact_family_semantically_bound':True,'resource_files':[],'parse_errors':[]}), \
                    mock.patch.object(probe.family.scanner,'retain_resources',return_value={'status':'COMPLETE'}), \
                    mock.patch.object(probe,'load',side_effect=load), \
                    mock.patch.object(probe.subprocess,'check_output',side_effect=git_output), \
                    mock.patch.object(probe.time,'sleep',side_effect=RuntimeError('SYNTHETIC_BOUND_WAIT')):
                    with self.assertRaises((subprocess.TimeoutExpired,RuntimeError)):probe.main()
                harvest=original_load(output/'raw-native-harvest.json')
                self.assertEqual(cleanup,['delete'])
                self.assertEqual(harvest['status'],'RAW_ONLY')
                self.assertEqual(harvest['files'][0]['sha256'],hashlib.sha256(raw_bytes).hexdigest())
                self.assertFalse((output/'result.json').exists())
                self.assertTrue((output/'fatal.txt').is_file())

    def test_harvest_keeps_unavailable_native_document_explicitly_raw(self):
        root=Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH',os.environ.get('TMPDIR',tempfile.gettempdir())))
        with tempfile.TemporaryDirectory(prefix='resolution-no-container-',dir=root) as folder:
            output=Path(folder)
            with mock.patch.object(probe.command_base,'command',return_value=subprocess.CompletedProcess([],1,'','')):
                result=probe.harvest_native('UNIT',output)
            self.assertEqual(result['status'],'RAW_ONLY')
            self.assertEqual(result['files'],[])
            self.assertEqual(result['errors'][0]['stage'],'raw-container')
            self.assertFalse(result['capture_use_authorized'])

    def test_cleanup_attempts_delete_after_shutdown_timeout(self):
        root=Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH',tempfile.gettempdir()))
        with tempfile.TemporaryDirectory(prefix='resolution-cleanup-',dir=root) as folder:
            calls=[]
            def command(*args,**kwargs):
                calls.append(args[2])
                if args[2]=='shutdown':raise subprocess.TimeoutExpired(args,180)
                return subprocess.CompletedProcess(args,0,'','')
            with mock.patch.object(probe.command_base,'command',side_effect=command):
                result=probe.cleanup_disposable('UNIT',Path(folder))
            self.assertEqual(calls,['shutdown','delete'])
            self.assertEqual(result['status'],'FAIL')
            self.assertEqual(result['errors'][0]['error_type'],'TimeoutExpired')
            self.assertEqual(result['steps'],[{'action':'delete','returncode':0}])
            self.assertEqual(probe.load(Path(folder)/'cleanup-result.json'),result)

    def test_cleanup_nonzero_exits_are_not_silently_successful(self):
        root=Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH',tempfile.gettempdir()))
        with tempfile.TemporaryDirectory(prefix='resolution-cleanup-exit-',dir=root) as folder:
            with mock.patch.object(probe.command_base,'command',return_value=subprocess.CompletedProcess([],7,'','')):
                result=probe.cleanup_disposable('UNIT',Path(folder))
            self.assertEqual(result['status'],'FAIL')
            self.assertEqual(result['errors'],[{'action':'shutdown','returncode':7},{'action':'delete','returncode':7}])

    def test_standalone_host_is_guarded_and_never_requests_photos(self):
        source=(probe.HERE/'PermissionResolutionHost.swift').read_text(encoding='utf-8')
        self.assertTrue(source.startswith('#if QA_FIXTURES && targetEnvironment(simulator)'))
        self.assertIn('Bundle.preferredLocalizations(from: available, forPreferences:',source)
        self.assertIn('Locale.canonicalLanguageIdentifier(from: appleLocale)',source)
        self.assertIn('ProcessInfo.processInfo.environment["SIMULATOR_ROOT"]',source)
        self.assertIn('simulatorRoot == expectedRoot',source)
        self.assertIn('"simulatorRoot": simulatorRoot',source)
        for forbidden in ('import Photos','requestAuthorization','loadAndReturnError','-AppleLanguages','-AppleLocale'):
            self.assertNotIn(forbidden,source)
        project=yaml.load((probe.HERE/'permission-resolution-project.yml').read_text(encoding='utf-8'),Loader=yaml.BaseLoader)
        self.assertEqual(set(project['targets']),{'PermissionResolutionHost'})
        self.assertIn('QA_FIXTURES',project['settings']['base']['SWIFT_ACTIVE_COMPILATION_CONDITIONS'])
        self.assertNotIn('NSPhotoLibraryUsageDescription',str(project))

if __name__=='__main__':unittest.main(verbosity=2)
