#!/usr/bin/env python3
"""Three fresh iOS calendar cases, no GaleriQ build, Apple account or final sources.

Compare baseline with two explicitly unproven AppleCalendar defaults spellings.
Compile exact product LocalDay/MonthKey/MonthText source slices unchanged into a
standalone app, inspect Foundation with/without existing capture arguments, and
retain Settings AX/pixels without language overrides or selection-button input.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import traceback

from run_permission_resource_probe import select_runtime

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BRANCH = 'hermes/store-concept-a-en'
WORKFLOW = 'GaleriQ Concept A - localized native sources'
RUNTIME = 'com.apple.CoreSimulator.SimRuntime.iOS-26-4'
BUNDLE = 'com.mrdevn4ever.galeriq.qacalendar.host'
CASES = (('baseline', None), ('defaults-gregory', 'gregory'), ('defaults-gregorian', 'gregorian'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)


def require_scope(env):
    expected = {'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_REF': 'refs/heads/' + BRANCH,
                'GITHUB_WORKFLOW': WORKFLOW, 'REQUESTED_LOCALES': 'calendar-probe',
                'REQUESTED_DEVICES': 'iphone-medium'}
    if any(env.get(key) != value for key, value in expected.items()):
        raise ValueError('Exact manual QA calendar diagnostic scope required')
    for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'):
        if type(env.get(key)) is not str or not re.fullmatch(r'[1-9][0-9]*', env[key]):
            raise ValueError('Canonical positive run/attempt required')
    if type(env.get('GITHUB_SHA')) is not str or not re.fullmatch(r'[0-9a-f]{40}', env['GITHUB_SHA']):
        raise ValueError('Full source SHA required')
    return {key: env[key] for key in (*expected, 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_SHA')}


def product_sources(root):
    local = root / 'Sources/PhotoMaidCore/Model/LocalDay.swift'
    month = root / 'Sources/PhotoMaidCore/Progress/MonthProgress.swift'
    format_ = root / 'PhotoMaid/DesignSystem/Formatting.swift'
    text = month.read_text(encoding='utf-8')
    start, end = 'public struct MonthKey: ', '\npublic enum MonthState:'
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError('Exact product MonthKey source boundaries changed')
    month_block = text[text.index(start):text.index(end)]
    text = format_.read_text(encoding='utf-8')
    start, end = 'enum MonthText {', '\nenum DateText {'
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError('Exact product MonthText source boundaries changed')
    format_block = text[text.index(start):text.index(end)]
    source = local.read_text(encoding='utf-8') + '\n' + month_block + '\n' + format_block
    if 'PhotoMaidCore' in source or 'enum DateText' in source or 'enum MonthState' in source:
        raise ValueError('Standalone source extraction crossed product boundaries')
    return source, {str(path.relative_to(root)).replace('\\', '/'): sha(path) for path in (local, month, format_)}


def inspect_foundation(value, capture_arguments):
    """Technical observation validation, never source-visual or user-setting PASS."""
    mode = 'capture-arguments' if capture_arguments else 'no-override'
    if type(value) is not dict or type(value.get('schema')) is not int or value['schema'] != 1 or value.get('mode') != mode:
        raise ValueError('Malformed actual native Foundation result')
    args = value.get('arguments')
    expected = ['-qa-probe-mode', mode]
    if capture_arguments:
        expected += ['-AppleLanguages', '(ar)', '-AppleLocale', 'ar_SA']
    if type(args) is not list or len(args) != len(expected) + 1 or args[1:] != expected:
        raise ValueError('Unexpected app arguments; locale result cannot be attributed')
    if value.get('locale') != 'ar_SA' or value.get('autoupdatingLocale') != 'ar_SA' or \
            not value.get('preferredLanguages') or value['preferredLanguages'][0] != 'ar' or \
            not value.get('bundlePreferredLocalizations') or value['bundlePreferredLocalizations'][0] != 'ar':
        raise ValueError('Actual native Arabic language or ar_SA locale changed')
    rows = value.get('rows')
    if type(rows) is not list or len(rows) != 4 or [r.get('monthKey') for r in rows if type(r) is dict] != \
            ['2026-11', '2026-10', '2026-09', '2026-08']:
        raise ValueError('Actual product month source coverage missing')
    for row in rows:
        if type(row.get('sectionYear')) is not int or row['sectionYear'] != 2026 or \
                type(row.get('actualMonthTextTitle')) is not str or not row['actualMonthTextTitle'] or \
                type(row.get('formatterCalendar')) is not str or not row['formatterCalendar']:
            raise ValueError('Incomplete actual MonthText observation')
    return {'technical_observation': 'PASS', 'current_calendar': value.get('currentCalendar'),
            'formatter_calendars': [row['formatterCalendar'] for row in rows],
            'gregorian_hypothesis': all(row['formatterCalendar'] == 'gregorian' for row in rows),
            'settings_user_selection': 'NOT RUN; inspect actual no-override Settings AX/PNG',
            'galeriq_month_pixels': 'NOT RUN'}


def command(*args, log, timeout=600, check=True, cwd=ROOT):
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        def text(value):
            return value.decode('utf-8', errors='replace') if isinstance(value, bytes) else value or ''
        log.write_text(text(error.stdout) + '\nSTDERR:\n' + text(error.stderr) + '\nCOMMAND_TIMED_OUT\n', encoding='utf-8')
        raise
    log.write_text(result.stdout + '\nSTDERR:\n' + result.stderr, encoding='utf-8')
    print(f'{result.returncode}: {args[:5]} -> {log.name}', flush=True)
    if check and result.returncode:
        raise ValueError(f'Command failed ({result.returncode}); inspect {log}')
    return result


def inspect_test_summary(value, udid):
    counts = {'totalTestCount': 3, 'passedTests': 3, 'failedTests': 0, 'skippedTests': 0, 'expectedFailures': 0}
    if type(value) is not dict or value.get('result') != 'Passed' or any(
            type(value.get(key)) is not int or value[key] != count for key, count in counts.items()):
        raise ValueError('Exactly three genuine passed/no-fail/no-skip native diagnostic tests required')
    configurations = value.get('devicesAndConfigurations')
    if type(configurations) is not list or len(configurations) != 1 or \
            configurations[0].get('device', {}).get('deviceId') != udid or \
            configurations[0].get('device', {}).get('platform') != 'iOS Simulator':
        raise ValueError('Native test summary belongs to a different simulator')
    return {key: value[key] for key in counts}


def read_globals(udid, folder, name):
    values = {}
    for key in ('AppleLanguages', 'AppleLocale', 'AppleCalendar'):
        result = command('xcrun', 'simctl', 'spawn', udid, 'defaults', 'read', '-g', key,
                         log=folder / f'{name}-{key}.log', check=False, timeout=90)
        values[key] = {'exit': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
    save(folder / f'{name}-globals.json', values)
    from concept_a_locales import primary_apple_language
    if values['AppleLanguages']['exit'] != 0 or primary_apple_language(values['AppleLanguages']['stdout']) != 'ar' or \
            values['AppleLocale']['exit'] != 0 or values['AppleLocale']['stdout'].strip() != 'ar_SA':
        raise ValueError('Actual simulator primary language/region not unchanged ar/ar_SA')
    return values


def build(output, temp, *, ui_source=None):
    work = temp / 'calendar-probe-work'
    work.mkdir(exist_ok=False)
    for name in ('CalendarProbeHost.swift', 'CalendarProbeUITests.swift'):
        shutil.copyfile(HERE / name, work / name)
    if ui_source is not None:
        # Standalone observed-user-setting diagnosis only, never product code.
        if Path(ui_source) != HERE / 'CalendarUserSelectionUITests.swift':
            raise ValueError('Only the project-owned standalone user-calendar test is supported')
        shutil.copyfile(ui_source, work / 'CalendarProbeUITests.swift')
    shutil.copyfile(HERE / 'calendar-project.yml', work / 'project.yml')
    source, binding = product_sources(ROOT)
    (work / 'ProductCalendarSources.swift').write_text(source, encoding='utf-8')
    binding = {'schema': 1, 'source_commit': os.environ['GITHUB_SHA'], 'product_file_sha256': binding,
               'compiled_slice_sha256': sha(work / 'ProductCalendarSources.swift'),
               'scope': 'Exact unchanged product source slices in standalone app; not GaleriQ runtime'}
    save(work / 'source-binding.json', binding)
    shutil.copyfile(work / 'source-binding.json', output / 'source-binding.json')
    shutil.copyfile(work / 'ProductCalendarSources.swift', output / 'ProductCalendarSources.swift')
    command('xcodegen', 'generate', log=output / 'xcodegen.log', cwd=work)
    derived = work / 'derived'
    command('xcodebuild', '-project', work / 'CalendarDiagnostics.xcodeproj', '-scheme', 'CalendarProbeUITests',
            '-destination', 'generic/platform=iOS Simulator', '-derivedDataPath', derived,
            '-enableCodeCoverage', 'NO', 'CODE_SIGNING_ALLOWED=YES', 'CODE_SIGN_IDENTITY=-',
            'CODE_SIGNING_REQUIRED=YES', 'build-for-testing', log=output / 'build.log', timeout=1200, cwd=work)
    configs = list((derived / 'Build/Products').glob('*.xctestrun'))
    if len(configs) != 1:
        raise ValueError('Exactly one standalone xctestrun required')
    return configs[0], binding


def one_case(name, calendar, config, output, binding):
    folder = output / name
    folder.mkdir()
    udid = None
    result = {'case': name, 'requested_AppleCalendar': calendar, 'status': 'FAIL',
              'galeriq_native_capture': 'NOT RUN', 'settings_selection': 'NOT RUN'}
    try:
        created = command('xcrun', 'simctl', 'create', 'GaleriQ Calendar QA ' + name,
                          'com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro', RUNTIME,
                          log=folder / 'create.log', timeout=180).stdout.strip()
        if not re.fullmatch(r'[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}', created):
            raise ValueError('Malformed actual disposable UDID')
        udid = created
        result['udid'] = udid
        command('xcrun', 'simctl', 'boot', udid, log=folder / 'first-boot.log', timeout=180)
        command('xcrun', 'simctl', 'bootstatus', udid, '-b', log=folder / 'first-bootstatus.log')
        command('xcrun', 'simctl', 'spawn', udid, 'defaults', 'write', '-g', 'AppleLanguages', '-array', 'ar', log=folder / 'write-language.log')
        command('xcrun', 'simctl', 'spawn', udid, 'defaults', 'write', '-g', 'AppleLocale', '-string', 'ar_SA', log=folder / 'write-locale.log')
        if calendar is not None:
            command('xcrun', 'simctl', 'spawn', udid, 'defaults', 'write', '-g', 'AppleCalendar', '-string', calendar, log=folder / 'write-calendar.log')
        command('xcrun', 'simctl', 'shutdown', udid, log=folder / 'shutdown-after-write.log', timeout=180)
        command('xcrun', 'simctl', 'boot', udid, log=folder / 'reboot.log', timeout=180)
        command('xcrun', 'simctl', 'bootstatus', udid, '-b', log=folder / 'reboot-bootstatus.log')
        before = read_globals(udid, folder, 'after-reboot')
        if calendar is not None and (before['AppleCalendar']['exit'] != 0 or before['AppleCalendar']['stdout'].strip() != calendar):
            raise ValueError('Requested calendar spelling not persisted after reboot')
        bundle = folder / 'calendar-ui.xcresult'
        test = command('xcodebuild', '-xctestrun', config, '-destination', f'id={udid}',
                       '-parallel-testing-enabled', 'NO', '-only-testing:CalendarProbeUITests/CalendarProbeUITests',
                       '-resultBundlePath', bundle, 'CODE_SIGNING_ALLOWED=YES', 'CODE_SIGN_IDENTITY=-',
                       'CODE_SIGNING_REQUIRED=YES', 'test-without-building',
                       log=folder / 'test.log', timeout=1500, check=False)
        result['xctest_exit'] = test.returncode
        if bundle.exists():
            summary = command('xcrun', 'xcresulttool', 'get', 'test-results', 'summary', '--path', bundle,
                              log=folder / 'xctest-summary.log', check=False)
            command('xcrun', 'xcresulttool', 'export', 'attachments', '--path', bundle,
                    '--output-path', folder / 'attachments', log=folder / 'export.log', check=False)
            if summary.returncode != 0:
                raise ValueError('Native xcresult summary not readable; raw bundle retained')
            result['native_tests'] = inspect_test_summary(json.loads(summary.stdout), udid)
        else:
            raise ValueError('Actual native xcresult missing')
        container = command('xcrun', 'simctl', 'get_app_container', udid, BUNDLE, 'data', log=folder / 'container.log').stdout.strip()
        modes = {}
        for mode, override in [('no-override', False), ('capture-arguments', True)]:
            target = folder / f'foundation-{mode}.json'
            shutil.copyfile(Path(container) / 'Documents' / target.name, target)
            value = json.loads(target.read_bytes())
            if value.get('sourceBinding') != binding:
                raise ValueError('Native compiled source binding differs')
            modes[mode] = inspect_foundation(value, override)
        result['foundation'] = modes
        read_globals(udid, folder, 'after-tests')
        if test.returncode != 0:
            raise ValueError('Native diagnostic tests failed; preserved actual output')
        result['status'] = 'DIAGNOSTIC_RECORDED; not user-calendar or GaleriQ source approval'
    except Exception as error:
        result['error'] = str(error)
        (folder / 'error.txt').write_text(traceback.format_exc(), encoding='utf-8')
    finally:
        if udid:
            command('xcrun', 'simctl', 'shutdown', udid, log=folder / 'cleanup-shutdown.log', check=False, timeout=180)
            command('xcrun', 'simctl', 'delete', udid, log=folder / 'cleanup-delete.log', check=False, timeout=180)
        save(folder / 'case.json', result)
    return result


def main():
    scope = require_scope(os.environ)
    output = Path(os.environ['RUNNER_TEMP']) / 'calendar-probe'
    output.mkdir(exist_ok=False)
    save(output / 'scope.json', scope)
    try:
        head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip()
        if head != scope['GITHUB_SHA'] or dirty:
            raise ValueError('Actual diagnostic checkout is not the pinned clean source')
        installed = command('xcrun', 'simctl', 'list', 'runtimes', '-j', log=output / 'runtimes.log')
        selected = select_runtime(json.loads(installed.stdout))
        save(output / 'runtime.json', selected)
        config, binding = build(output, Path(os.environ['RUNNER_TEMP']))
        results = []
        for name, calendar in CASES:
            results.append(one_case(name, calendar, config, output, binding))
            save(output / f'progress-{len(results)}.json', {'cases': results, 'apple_access': False})
        save(output / 'result.json', {'schema': 1, 'cases': results, 'source_binding': binding,
             'recorded_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'galeriq_month_pixels': 'NOT RUN', 'source_visual': 'NOT RUN', 'apple_access': False})
        return 0 if all(row['status'].startswith('DIAGNOSTIC_RECORDED') for row in results) else 1
    except Exception:
        (output / 'fatal.txt').write_text(traceback.format_exc(), encoding='utf-8')
        raise


if __name__ == '__main__':
    # Sibling store locale parsing is used only for exact OS-global validation.
    import sys
    sys.path.insert(0, str(HERE.parent))
    raise SystemExit(main())