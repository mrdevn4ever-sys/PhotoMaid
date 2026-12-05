#!/usr/bin/env python3
"""Observe public iOS Bundle resource selection, not a Photos permission route.

One standalone simulator host; no GaleriQ build, fixture, privacy input, account,
upload or map activation. Preserve exact resource names and all native errors.
"""
from __future__ import annotations
import datetime
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import concept_a_locales as locales
import run_calendar_probe as command_base
import run_tcc_family_probe as family
import strict_resource_io as strict

TASK = 'permission-resolution'
BUNDLE = 'com.mrdevn4ever.galeriq.qapermissionresolution'
MODES = ('language-only', 'canonical-regional-language')
KEYS = (family.INITIAL, family.REMINDER, 'REQUEST_ACCESS_LIMITED_kTCCServicePhotos_FULL',
        'REQUEST_ACCESS_DENY_kTCCServicePhotos', 'REQUEST_ACCESS_SERVICE_kTCCServicePhotos_FULL')

def require(value, message):
    if not value: raise ValueError(message)

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load(path):
    return json.loads(Path(path).read_bytes(), object_pairs_hook=lambda p: dict(strict.unique_pairs(p)),
                      parse_constant=strict.reject_constant)

def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)

def require_scope(env):
    require(all(type(env.get(key)) is str for key in ('GITHUB_EVENT_NAME','GITHUB_REF','GITHUB_WORKFLOW',
        'REQUESTED_LOCALES','REQUESTED_DEVICES','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','GITHUB_SHA')),
        'Exact string-valued manual scope pins required')
    require(env.get('REQUESTED_LOCALES') == TASK, 'Exact manual resource-resolution task required')
    scope = family.require_scope({**env, 'REQUESTED_LOCALES': family.TASK})
    return {**scope, 'REQUESTED_LOCALES': TASK}

def request(scope, runtime_resource_root):
    locales.validate()
    require(type(runtime_resource_root) is str and runtime_resource_root.startswith('/') and
            runtime_resource_root.endswith('/RuntimeRoot') and '..' not in PurePosixPath(runtime_resource_root).parts,
            'Exact absolute installed simulator runtime root required; never host /System')
    return {'schema': 2, 'task': TASK, 'run': scope['GITHUB_RUN_ID'], 'attempt': scope['GITHUB_RUN_ATTEMPT'],
            'commit': scope['GITHUB_SHA'], 'targets': list(locales.LOCALES.values()),
            'runtime_resource_root': runtime_resource_root,
            'modes': list(MODES), 'native_permission_route': 'NOT RUN', 'capture_use_authorized': False}

def standalone_build_arguments(work, derived):
    # This lane builds a standalone observer, not an XCTest bundle. The real
    # Xcode 26.6 diagnostic rejected -enableCodeCoverage even with value NO:
    # that command-line flag is legal only for testing actions.
    return ('xcodebuild', '-project', work/'PermissionResourceResolution.xcodeproj',
            '-scheme', 'PermissionResolutionHost', '-configuration', 'Debug',
            '-destination', 'generic/platform=iOS Simulator', '-derivedDataPath', derived,
            'CODE_SIGNING_ALLOWED=YES', 'CODE_SIGN_IDENTITY=-', 'CODE_SIGNING_REQUIRED=YES', 'build')

def inspect_native(value, expected, input_sha, inventory, tables, runtime_version, launched_at):
    """Fail-closed actual native wire validation, never permission UI approval."""
    require(type(value) is dict and type(value.get('schema')) is int and value['schema'] == 2,
            'Actual native schema')
    require(value.get('status') == 'RESOURCE_RESOLUTION_OBSERVED' and value.get('errors') == [],
            'Native resource resolution partial/failed; preserve errors')
    require(value.get('inputSHA256') == input_sha and json.dumps(value.get('input'), sort_keys=True) ==
            json.dumps(expected, sort_keys=True), 'Native input/run/attempt/commit binding')
    require(type(value.get('arguments')) is list and len(value['arguments']) == 1 and
            type(value['arguments'][0]) is str and value['arguments'][0].endswith('/PermissionResolutionHost'),
            'Standalone native host must have no language overrides or other arguments')
    require(value.get('systemVersion') == runtime_version, 'Actual native runtime version')
    resource_root = expected['runtime_resource_root']
    require(value.get('simulatorRoot') == resource_root, 'Actual simulator process root differs from installed runtime')
    require(value.get('bundlePath') == resource_root + '/' + family.FAMILY.as_posix(),
            'Actual resource bundle must be inside the bound simulator runtime, not host /System')
    for key in ('captureUseAuthorized', 'appleAccountAccess'):
        require(value.get(key) is False, 'Diagnostic cannot authorize captures or Apple access')
    for key in ('nativePermissionRoute', 'effectiveFullPhotosAccess'):
        require(value.get(key) == 'NOT RUN', 'Resource observation is not native permission evidence')
    require(type(value.get('observedAt')) in (int,float) and math.isfinite(value['observedAt']) and
            launched_at <= value['observedAt'] <= time.time() + 60, 'Fresh native observation timestamp')
    require(type(value.get('processLocale')) is str and bool(value['processLocale']) and
            type(value.get('processPreferredLanguages')) is list and value['processPreferredLanguages'] and
            all(type(s) is str and s for s in value['processPreferredLanguages']), 'Actual native process locale')
    available = value.get('availableLocalizations')
    require(type(available) is list and available and all(type(s) is str and s for s in available) and
            available == sorted(set(available)), 'Actual native available resource localizations')
    require(inventory.get('exact_family_semantically_bound') is True and inventory.get('scoped_scan_complete') is True,
            'Actual mounted resource inventory must independently pass scoped completeness')
    resources = {row['resource']:row['resource_sha256'] for row in inventory['resource_files']}
    require(len(resources) == len(inventory['resource_files']) and set(resources) == set(tables),
            'Complete exact mounted resource table coverage')
    targets = {row['store_locale']:row for row in expected['targets']}
    rows = value.get('rows')
    require(type(rows) is list and len(rows) == len(targets) * len(MODES), 'Exact per-Store two-mode native coverage')
    seen = set(); observed = []
    for row in rows:
        require(type(row) is dict and type(row.get('target')) is dict, 'Actual native row/target shape')
        store = row['target'].get('store_locale'); mode = row.get('mode')
        require(type(store) is str and store in targets and mode in MODES and (store,mode) not in seen,
                'Unknown or duplicate native Store/mode row')
        require(json.dumps(row['target'],sort_keys=True) == json.dumps(targets[store],sort_keys=True),
                'Actual target differs from exact shipped-language/region request')
        seen.add((store,mode))
        preferences = row.get('preferences'); preferred = row.get('preferredLocalizations')
        require(type(preferences) is list and len(preferences) == 1 and type(preferences[0]) is str and
                bool(preferences[0]) and type(preferred) is list and preferred and
                all(type(s) is str and s in available for s in preferred) and len(set(preferred)) == len(preferred),
                'Actual explicit Bundle preferences/selection')
        if mode == 'language-only':
            require(preferences == [targets[store]['language']], 'Language-only preference was normalized or replaced')
        require(row.get('selectedLocalization') == preferred[0], 'Actual preferred resource selection')
        path = row.get('resourcePath')
        require(type(path) is str and path.startswith(resource_root + '/'),
                'Actual native resource must be inside the bound runtime, not host /System')
        relative = path[len(resource_root)+1:]; parts = PurePosixPath(relative).parts
        require(relative in resources and len(parts) == 6 and tuple(parts[:4]) == family.FAMILY.parts and
                parts[4].endswith('.lproj') and parts[5] == 'Localizable.strings' and '..' not in parts,
                'Actual selected resource not in independently inventoried literal family')
        require(row.get('resourceSHA256') == resources[relative], 'Native/mounted runtime raw resource hash')
        values = row.get('values'); table = tables[relative]
        require(type(values) is dict and set(values) == set(KEYS) and all(
                type(values[k]) is str and values[k] and values[k] == table.get(k) for k in KEYS),
                'Actual initial Photos/companion/reminder keys differ from raw bytes')
        observed.append({'store_locale':store,'language':targets[store]['language'],'apple_locale':targets[store]['apple_locale'],
            'mode':mode,'preferences':preferences,'selected_localization':preferred[0],
            'actual_resource_locale':parts[4][:-6], 'resource':relative,'resource_sha256':resources[relative],
            'initial_full_access_label':values[family.INITIAL], 'reminder_label':values[family.REMINDER],
            'native_permission_route':'NOT RUN','capture_use_authorized':False})
    require(seen == {(store,mode) for store in targets for mode in MODES}, 'Missing native Store/mode cases')
    return {'status':'PASS - actual resource resolution only','store_locales':len(targets),
        'ui_languages':len({r['language'] for r in targets.values()}),'observations':len(observed),'rows':observed,
        'native_permission_route':'NOT RUN','effective_full_photos_access':'NOT RUN','capture_use_authorized':False}

def harvest_native(udid, output):
    """Retain any result/error bytes before cleanup, even after launch timeout.

    Raw copies may be incomplete/unbound; only inspect_native can validate them.
    """
    result = {'status':'RAW_ONLY', 'documents_current_phase':'UNPROVED until native input/freshness audit',
              'files':[], 'errors':[], 'capture_use_authorized':False}
    try:
        read = command_base.command('xcrun','simctl','get_app_container',udid,BUNDLE,'data',
            log=output/'harvest-container.log',timeout=90,check=False)
        require(read.returncode == 0 and read.stdout.strip(), 'Raw native data container unavailable')
        documents = Path(read.stdout.strip())/'Documents'
        raw_output = output/'raw-native-Documents'; raw_output.mkdir(exist_ok=False)
        for name in ('resource-resolution.json','resource-resolution-error.json'):
            source = documents/name
            try:
                if not source.is_file():
                    result['errors'].append({'file':name,'error_type':'NotPublished'})
                    continue
                target = raw_output/name
                shutil.copyfile(source,target)
                result['files'].append({'file':'raw-native-Documents/'+name,'bytes':target.stat().st_size,
                    'sha256':sha(target),'validation':'NOT RUN; raw bytes only'})
            except Exception as error:
                result['errors'].append({'file':name,'error_type':type(error).__name__,'error':str(error)})
    except Exception as error:
        result['errors'].append({'stage':'raw-container','error_type':type(error).__name__,'error':str(error)})
    save(output/'raw-native-harvest.json',result)
    return result

def cleanup_disposable(udid, output):
    result = {'status':'PASS', 'steps':[], 'errors':[]}
    for action in ('shutdown','delete'):
        try:
            command = command_base.command('xcrun','simctl',action,udid,
                log=output/('cleanup-'+action+'.log'),timeout=180,check=False)
            result['steps'].append({'action':action,'returncode':command.returncode})
            if command.returncode != 0:
                result['errors'].append({'action':action,'returncode':command.returncode})
        except Exception as error:
            result['errors'].append({'action':action,'error_type':type(error).__name__,'error':str(error)})
    if result['errors']: result['status'] = 'FAIL'
    try:
        save(output/'cleanup-result.json',result)
    except Exception as error:
        result['status'] = 'FAIL'
        result['errors'].append({'action':'save-cleanup-receipt','error_type':type(error).__name__})
    return result

def main():
    scope = require_scope(os.environ)
    output = Path(os.environ['RUNNER_TEMP']) / TASK; output.mkdir(exist_ok=False)
    save(output/'scope.json',scope)
    udid = None
    try:
        require(subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip() == scope['GITHUB_SHA'] and
                not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip(), 'Pinned clean source')
        installed = command_base.command('xcrun','simctl','list','runtimes','-j',log=output/'runtimes.log')
        runtime = family.broad.select_runtime(json.loads(installed.stdout)); save(output/'runtime.json',runtime)
        mounted = Path(runtime['bundlePath'])/'Contents/Resources/RuntimeRoot'
        labels = load(HERE/'observed-photos-access-labels.json')
        proof = load(HERE/'observed-photos-access-label-provenance.json')
        family.broad.validate_label_provenance(labels,proof)
        inventory = family.inventory(mounted,labels); save(output/'exact-family-inventory.json',inventory)
        retained = family.scanner.retain_resources({'groups':[{'actual_resource_values':inventory['resource_files']}],
            'anchor_hit_groups':[], 'parse_errors':inventory['parse_errors']},mounted,output/'actual-resources')
        save(output/'resource-retention.json',retained)
        require(inventory['exact_family_semantically_bound'] is True and retained['status'] == 'COMPLETE',
                'Independent mounted exact resource-family gate')
        tables = {r['resource']:strict.decode((output/'actual-resources'/r['resource']).read_bytes())
                  for r in inventory['resource_files']}
        work = Path(os.environ['RUNNER_TEMP'])/'permission-resolution-work'; work.mkdir(exist_ok=False)
        shutil.copyfile(HERE/'PermissionResolutionHost.swift',work/'PermissionResolutionHost.swift')
        shutil.copyfile(HERE/'permission-resolution-project.yml',work/'project.yml')
        expected = request(scope, mounted.as_posix()); save(work/'resolution-input.json',expected)
        shutil.copyfile(work/'resolution-input.json',output/'resolution-input.json')
        command_base.command('xcodegen','generate',cwd=work,log=output/'xcodegen.log')
        derived = work/'derived'
        command_base.command(*standalone_build_arguments(work,derived),
            cwd=work,log=output/'build.log',timeout=1200)
        app = derived/'Build/Products/Debug-iphonesimulator/PermissionResolutionHost.app'
        require(app.is_dir(), 'Actual standalone native product missing')
        created = command_base.command('xcrun','simctl','create','GaleriQ Resource Resolution QA',
            'com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro',command_base.RUNTIME,
            log=output/'create.log',timeout=180).stdout.strip()
        require(re.fullmatch(r'[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}',created), 'Actual disposable UDID')
        udid = created
        command_base.command('xcrun','simctl','boot',udid,log=output/'boot.log',timeout=180)
        command_base.command('xcrun','simctl','bootstatus',udid,'-b',log=output/'bootstatus.log')
        command_base.command('xcrun','simctl','install',udid,app,log=output/'install.log',timeout=180)
        container = command_base.command('xcrun','simctl','get_app_container',udid,BUNDLE,'data',
            log=output/'container.log',timeout=90).stdout.strip()
        source = Path(container)/'Documents/resource-resolution.json'
        require(not source.exists(), 'Never accept stale native Documents')
        launched_at = time.time()
        command_base.command('xcrun','simctl','launch',udid,BUNDLE,log=output/'launch.log',timeout=180)
        deadline = time.monotonic()+90
        while not source.is_file() and time.monotonic()<deadline: time.sleep(0.2)
        require(source.is_file(), 'Native host did not publish a fresh resource observation')
        shutil.copyfile(source,output/'resource-resolution-native.json')
        value = load(output/'resource-resolution-native.json')
        audit = inspect_native(value,expected,sha(output/'resolution-input.json'),inventory,tables,runtime['version'],launched_at)
        save(output/'native-resource-audit.json',audit)
        save(output/'result.json',{'schema':1,'status':'PASS - native resource resolution only','scope':scope,
            'native_result_sha256':sha(output/'resource-resolution-native.json'),'input_sha256':sha(output/'resolution-input.json'),
            'inventory_sha256':sha(output/'exact-family-inventory.json'),'audit_sha256':sha(output/'native-resource-audit.json'),
            'host_source_sha256':sha(HERE/'PermissionResolutionHost.swift'),'driver_sha256':sha(__file__),
            'udid':udid,'runtime':runtime,'native_permission_route':'NOT RUN','capture_use_authorized':False,'apple_access':False})
        print(json.dumps({k:audit[k] for k in ('status','store_locales','ui_languages','observations','capture_use_authorized')},indent=2))
        return 0
    except Exception:
        (output/'fatal.txt').write_text(traceback.format_exc(),encoding='utf-8')
        raise
    finally:
        if udid:
            # Always attempt raw retention before deleting this disposable
            # device; a timeout/partial document is not a successful observation.
            try:
                harvest_native(udid,output)
            finally:
                cleanup = cleanup_disposable(udid,output)
                # Retain an existing diagnostic/harvest exception. A cleanup
                # failure on an otherwise successful run still fails the lane.
                if sys.exc_info()[0] is None:
                    require(cleanup['status'] == 'PASS', 'Disposable cleanup failed; inspect retained cleanup result')

if __name__ == '__main__': raise SystemExit(main())
