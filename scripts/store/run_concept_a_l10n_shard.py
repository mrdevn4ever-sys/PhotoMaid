#!/usr/bin/env python3
"""One QA simulator build and one disposable UDID per shard; 5-6 captures.

The runner starts with the approved 37-resource artifact. Each UI language gets
the SAME simulator fully erased before each language, global OS locale/region
write + reboot + readback, app
launch args, native test09, exact-locale evidence and fail-closed collector.
A shared language is never falsely represented as a separately captured region;
Store marketing copy is produced separately and is explicitly NOT RUN here.
"""
from __future__ import annotations

import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

import concept_a_locales as locales
import concept_a_3b_contract as three_b

ROOT = locales.ROOT
SOURCE = ROOT / 'app-store/concepts/A/v4-source-media'
ALLOWLIST = ROOT / 'app-store/concepts/A/qa/v4-fixture-source-allowlist.json'


def run(*args, env=None, output=None, timeout=1800):
    cmd = [str(arg) for arg in args]
    print('+', ' '.join(cmd), flush=True)
    if output:
        with Path(output).open('w', encoding='utf-8') as stream:
            result = subprocess.run(cmd, cwd=ROOT, env=env, stdout=stream,
                                    stderr=subprocess.STDOUT, timeout=timeout)
            if result.returncode:
                stream.flush()
                last = Path(output).read_text(encoding='utf-8', errors='replace').splitlines()[-80:]
                print('\n'.join(last), file=sys.stderr)
    else:
        result = subprocess.run(cmd, cwd=ROOT, env=env, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f'Exit {result.returncode}: {cmd[0]} (saved log: {output})')


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def fixture_rows(folder):
    value = json.loads((folder / 'fixture-manifest.json').read_text(encoding='utf-8'))
    if value.get('status') != 'PASS' or value.get('images') != 35 or value.get('videos') != 2:
        raise ValueError('A complete hash-verified 35-photo/two-video fixture is required')
    records = value['records']
    if (len(records) != 37 or len(set(row['file'] for row in records)) != 37
            or not all(type(row['file']) is str and Path(row['file']).name == row['file']
                       and (folder / row['file']).is_file() and not (folder / row['file']).is_symlink()
                       and (folder / row['file']).parent == folder for row in records)):
        raise ValueError('Exactly 37 non-symlink canonical root-level fixture resources are required')
    for record in records:
        path = folder / record['file']
        with path.open('rb') as source:
            actual_hash = hashlib.file_digest(source, 'sha256').hexdigest()
        if (type(record.get('bytes')) is not int or record['bytes'] != path.stat().st_size
                or type(record.get('sha256')) is not str
                or actual_hash != record['sha256']):
            raise ValueError('Downloaded fixture resource bytes differ from its verified manifest: ' + record['file'])
    return records


def build(temp):
    derived = temp / 'store-build'
    evidence = temp / 'l10n-shard'
    evidence.mkdir(parents=True, exist_ok=True)
    run('xcodegen', 'generate', timeout=1200, output=evidence / 'xcodegen.log')
    with (evidence / 'xcode.txt').open('w', encoding='utf-8') as text:
        subprocess.run(['xcodebuild', '-version'], check=True, stdout=text)
    run('xcodebuild', '-project', 'PhotoMaid.xcodeproj', '-scheme', 'PhotoMaid',
        '-destination', 'generic/platform=iOS Simulator', '-derivedDataPath', derived,
        '-enableCodeCoverage', 'NO', 'CODE_SIGNING_ALLOWED=YES', 'CODE_SIGN_IDENTITY=-',
        'CODE_SIGNING_REQUIRED=YES', '-skipPackagePluginValidation', '-skipMacroValidation',
        'build-for-testing', output=evidence / 'build.log', timeout=3000)
    app = derived / 'Build/Products/Debug-iphonesimulator/PhotoMaid.app'
    assert app.is_dir(), 'Actual built simulator app missing'
    assert list((derived / 'Build/Products').glob('*.xctestrun')), 'Actual test bundle run configuration missing'
    return derived


def capture(row, root, derived, fixture, udid, device_report):
    store = row['store_locale']
    folder = root / row['language']
    folder.mkdir(parents=True, exist_ok=True)
    manifest = fixture / 'fixture-manifest.json'
    shutil.copyfile(manifest, folder / 'fixture-manifest.json')
    # The actual build/toolchain receipt is shard-wide but each independently
    # collected language needs its own immutable reference to those bytes.
    shutil.copyfile(root / 'xcode.txt', folder / 'xcode.txt')
    save(folder / 'locale-map.json', locales.resolve(store))
    save(folder / 'store-locale-binding.json', {
        'schema': 1, 'store_locales': row['store_locales'],
        'native_capture_store_locale': store,
        'native_capture_region': row['region'],
        'native_capture_apple_locale': row['apple_locale'],
        'requested_store_regions': {alias: locales.resolve(alias)['region'] for alias in row['store_locales']},
        'copy_status': 'NOT RUN; separate Store-locale marketing copy',
        'region_note': 'A shared UI language has exactly one actual native regional capture; do not mislabel it as other regions.',
    })
    env = os.environ.copy()
    env.update({'CAPTURE_MODE': 'concept-a-l10n', 'CAPTURE_STORE_LOCALE': store,
                'CAPTURE_LOCALE': row['language'], 'CAPTURE_APPLE_LOCALE': row['apple_locale'],
                'CAPTURE_FIXTURE_MANIFEST': str(manifest), 'STORE_DEVICE': 'iphone-medium'})
    shutil.copyfile(device_report, folder / 'device.json')
    issues = []
    try:
        # Erase this job's disposable simulator, including prior PhotoKit,
        # keychain, app container, settings and permissions. Reuse only its UDID;
        # never carry a previous locale's data/caches into the next capture.
        run('xcrun', 'simctl', 'erase', udid, timeout=600)
        run('xcrun', 'simctl', 'boot', udid, timeout=180)
        run('xcrun', 'simctl', 'bootstatus', udid, '-b', timeout=600)
        run('xcrun', 'simctl', 'shutdown', udid, timeout=180)
        run(sys.executable, ROOT / 'scripts/store/empty_simulator_photos.py', udid,
            output=folder / 'empty-library.log', timeout=180)
        run('xcrun', 'simctl', 'boot', udid, timeout=180)
        run('xcrun', 'simctl', 'bootstatus', udid, '-b', timeout=600)
        run('xcrun', 'simctl', 'spawn', udid, 'defaults', 'write', '-g', 'AppleLanguages', '-array', row['language'])
        run('xcrun', 'simctl', 'spawn', udid, 'defaults', 'write', '-g', 'AppleLocale', '-string', row['apple_locale'])
        # Restart SpringBoard, not just the target app. App launch pins remain
        # independent; global defaults alone cannot prove OS alert language.
        run('xcrun', 'simctl', 'shutdown', udid, timeout=180)
        run('xcrun', 'simctl', 'boot', udid, timeout=180)
        run('xcrun', 'simctl', 'bootstatus', udid, '-b', timeout=600)
        for key, path in [('AppleLanguages', 'simulator-languages.txt'),
                          ('AppleLocale', 'simulator-region.txt')]:
            run('xcrun', 'simctl', 'spawn', udid, 'defaults', 'read', '-g', key,
                output=folder / path, timeout=180)
        languages = (folder / 'simulator-languages.txt').read_text(encoding='utf-8')
        region = (folder / 'simulator-region.txt').read_text(encoding='utf-8').strip()
        if locales.primary_apple_language(languages) != row['language'] or row['apple_locale'] != region:
            raise ValueError('Actual simulator primary language/region readback disagrees')
        run('xcrun', 'simctl', 'ui', udid, 'appearance', 'dark')
        # Actual supported system Dynamic Type, not a per-view/app font override.
        # Smoke 3 proved Arabic/Japanese medium complete, but the longer German
        # footer still clipped. Change only de to real system extra-small;
        # retain en large and every other localized medium capture presentation.
        content_size = three_b.text_size_policy(row['language'])[0]
        run('xcrun', 'simctl', 'ui', udid, 'content_size', content_size)
        run('xcrun', 'simctl', 'ui', udid, 'content_size', output=folder / 'content-size.txt')
        # simctl accepts extra-small, but the retained real readback is extra-Small.
        # Do not casefold unknown values or weaken the independent UIKit XS gate.
        if (folder / 'content-size.txt').read_text(encoding='utf-8').strip() != three_b.text_size_readback(row['language']):
            raise ValueError('Actual simulator system text-size readback disagrees')
        run('xcrun', 'simctl', 'status_bar', udid, 'override', '--time', '9:41',
            '--dataNetwork', 'wifi', '--wifiBars', '3', '--cellularMode', 'active',
            '--cellularBars', '4', '--batteryState', 'discharging', '--batteryLevel', '100')
        (folder / 'status-bar.txt').write_text('simctl override 9:41 wifi 3 cellular 4 discharging 100; visual inspection NOT RUN\n', encoding='utf-8')
        for record in fixture_rows(fixture):
            run('xcrun', 'simctl', 'addmedia', udid, fixture / record['file'], timeout=240)
        app = derived / 'Build/Products/Debug-iphonesimulator/PhotoMaid.app'
        run('xcrun', 'simctl', 'install', udid, app, timeout=240)
        run('xcrun', 'simctl', 'privacy', udid, 'grant', 'photos', 'com.mrdevn4ever.photomaid')
        run('bash', ROOT / 'scripts/store/capture.sh', udid, derived, folder, env=env,
            output=folder / 'capture-driver.log', timeout=7200)
    except Exception as error:
        issues.append('capture: ' + str(error))
    finally:
        # Settings and the app must not silently leave a different primary OS
        # language behind. This is independent of the dialog's actual pixel QA.
        try:
            after = {}
            for key in ('AppleLanguages', 'AppleLocale'):
                actual = subprocess.run(['xcrun', 'simctl', 'spawn', udid, 'defaults', 'read', '-g', key],
                                        cwd=ROOT, capture_output=True, text=True, timeout=90)
                after[key] = {'exit': actual.returncode, 'stdout': actual.stdout, 'stderr': actual.stderr}
            save(folder / 'system-locale-after-test.json', {'schema': 1, 'language': row['language'],
                'apple_locale': row['apple_locale'], 'readback': after, 'native_dialog_language_visual': 'NOT RUN'})
            if (any(value['exit'] != 0 for value in after.values())
                    or locales.primary_apple_language(after['AppleLanguages']['stdout']) != row['language']
                    or after['AppleLocale']['stdout'].strip() != row['apple_locale']):
                issues.append('post-test system locale changed or unreadable; inspect system-locale-after-test.json')
        except Exception as error:
            issues.append('post-test system locale readback: ' + str(error))
        try:
            run('xcrun', 'simctl', 'shutdown', udid, timeout=180)
        except Exception:
            pass # Already stopped after a failed setup; next iteration still erases it.
        # The collector does independent media re-verification and writes FAIL
        # provenance even when the native test or setup fails.
        try:
            run(sys.executable, ROOT / 'scripts/store/collect_concept_a_l10n_provenance.py', folder,
                '--sources', SOURCE, '--allowlist', ALLOWLIST, '--fixture-root', fixture,
                '--locale', store, env=env, output=folder / 'collector.log', timeout=1800)
        except Exception as error:
            issues.append('collector: ' + str(error))
        if not issues:
            try:
                native = folder / 'capture_provenance.json'
                provenance = json.loads(native.read_text(encoding='utf-8'))
                if provenance.get('status') != 'PASS':
                    issues.append('collector: canonical native provenance did not PASS')
                else:
                    linked = folder / 'store-locale-provenance'
                    linked.mkdir(exist_ok=True)
                    native_sha = hashlib.sha256(native.read_bytes()).hexdigest()
                    source_hashes = {source['file']: source['sha256'] for source in provenance['screens']}
                    if len(source_hashes) != 12 or len(provenance['screens']) != 12:
                        raise ValueError('The 12 distinct native r5 sources must all bind each Store-locale alias')
                    for alias in row['store_locales']:
                        target = locales.resolve(alias)
                        save(linked / f'{alias}.json', {
                            'schema': 1, 'store_locale': alias,
                            'ui_language': row['language'], 'store_region': target['region'],
                            'capture_store_locale': store, 'capture_apple_locale': row['apple_locale'],
                            'capture_region': row['region'],
                            'same_native_region': target['region'] == row['region'],
                            'native_provenance_sha256': native_sha,
                            'native_sources_sha256': source_hashes,
                            'run_id': provenance['run']['run_id'],
                            'run_attempt': provenance['run']['run_attempt'],
                            'capture_commit': provenance['run']['commit'],
                            'native_capture_status': 'PASS',
                            'image3_variant': three_b.variant(row['language']),
                            'image3_proof_sha256': provenance['gates']['image3_variant'].get('proof_sha256'),
                            'system_dialog_language_visual': 'NOT RUN',
                            'store_readiness_status': 'NOT RUN',
                            'marketing_copy_status': 'NOT RUN; separately generated for this Store locale',
                        })
            except Exception as error:
                issues.append('alias binding: ' + str(error))
        if issues:
            save(folder / 'capture-issues.json', {'store_locale': store, 'language': row['language'],
                                                  'status': 'FAIL', 'errors': issues})
    return {'language': row['language'], 'store_locales': row['store_locales'],
            'native_source_status': 'FAIL' if issues else 'PASS',
            'store_readiness_status': 'NOT RUN',
            'status': 'FAIL' if issues else 'PASS', 'errors': issues}


def main():
    temp = Path(os.environ['RUNNER_TEMP']).resolve()
    root = temp / 'l10n-shard'
    root.mkdir(parents=True, exist_ok=True)
    rows = json.loads(os.environ['CAPTURE_SHARD'])
    ios_runtime = os.environ['CAPTURE_IOS_RUNTIME']
    if ios_runtime not in ('26.4', '26.5'):
        raise ValueError('Localized runtime investigation requires an explicit real iOS 26.4/26.5 pin')
    if type(rows) is not list or not 1 <= len(rows) <= 6 or len(set(row['language'] for row in rows)) != len(rows):
        raise ValueError('Each acquired macOS shard requires one to six distinct native UI languages')
    selected = {store for row in rows for store in row['store_locales']}
    if len(selected) != sum(len(row['store_locales']) for row in rows):
        raise ValueError('Store alias repeated within a shard')
    for row in rows:
        if (locales.resolve(row['store_locale']) != {k: row[k] for k in ('store_locale', 'language', 'region', 'apple_locale', 'rtl')}
                or row['store_locale'] not in row['store_locales']
                or not all(locales.resolve(s)['language'] == row['language'] for s in row['store_locales'])):
            raise ValueError('Shard contains noncanonical Store-language/region aliases')
    fixture = temp / 'concept-a-fixture'
    fixture_rows(fixture)
    derived = build(temp)
    results = []
    udid = None
    try:
        device_report = root / 'device.json'
        # A transient CoreSimulator create/list race may recover within this
        # acquired runner; retry at most once. This cannot requeue a GitHub job
        # that never received any macOS runner at all.
        for attempt in range(2):
            try:
                run(sys.executable, ROOT / 'scripts/store/create_capture_simulator.py',
                    'iphone-medium', device_report, '--ios-runtime', ios_runtime,
                    output=root / f'simulator-create-{attempt + 1}.log', timeout=600)
                break
            except Exception:
                if attempt == 1:
                    raise
        udid = json.loads(device_report.read_text(encoding='utf-8'))['udid']
        if json.loads(device_report.read_text(encoding='utf-8')).get('runtime_requested') != ios_runtime:
            raise ValueError('Simulator runtime receipt differs from this QA shard pin')
        for row in rows:
            result = capture(row, root, derived, fixture, udid, device_report)
            results.append(result)
            save(root / 'shard-result.json', {'native_source_status': 'FAIL' if any(x['status'] == 'FAIL' for x in results) else 'IN PROGRESS',
                                             'store_readiness_status': 'NOT RUN',
                                             'status': 'FAIL' if any(x['status'] == 'FAIL' for x in results) else 'IN PROGRESS',
                                             'results': results, 'capture_count': len(results),
                                             'selected_store_locale_count': sum(len(x['store_locales']) for x in results),
                                             'same_disposable_simulator_udid': udid})
    finally:
        if udid:
            try:
                run('xcrun', 'simctl', 'shutdown', udid, timeout=180)
            except Exception:
                pass
            run('xcrun', 'simctl', 'delete', udid, timeout=180)
    save(root / 'shard-result.json', {'native_source_status': 'FAIL' if any(x['status'] == 'FAIL' for x in results) else 'PASS',
                                     'store_readiness_status': 'NOT RUN',
                                     'status': 'FAIL' if any(x['status'] == 'FAIL' for x in results) else 'PASS',
                                     'results': results, 'capture_count': len(results),
                                     'selected_store_locale_count': sum(len(x['store_locales']) for x in results),
                                     'same_disposable_simulator_udid': udid})
    print(json.dumps({'status': 'FAIL' if any(x['status'] == 'FAIL' for x in results) else 'PASS',
                      'results': results}, ensure_ascii=False), flush=True)
    return 0 if all(x['status'] == 'PASS' for x in results) else 1

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print('Shard setup/build FAILED:', repr(error), file=sys.stderr)
        traceback.print_exc()
        raise SystemExit(1)
