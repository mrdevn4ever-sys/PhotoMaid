#!/usr/bin/env python3
"""One real Settings Gregorian selection, reboot, unchanged Foundation observations.

No GaleriQ build, PhotoKit interaction, Apple account or Store-source approval.
If the real setting changes AppleLocale, retain it and fail the exact-ar_SA
workaround gate; never normalize or rewrite that value to make the gate pass.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import traceback
import unicodedata

import run_calendar_probe as base
import strict_resource_io as strict

PHASES = (
    ('before-selection', 'test00FoundationBeforeSelection'),
    ('after-selection', 'test01SelectGregorianAndObserve'),
    ('after-reboot', 'test02ObserveAfterRebootWithoutSelectionInput'),
)
CLASS = 'CalendarUserSelectionUITests'


def require(value, message):
    if not value:
        raise ValueError(message)


def load(path):
    # Resource decoding uses a UniqueDict subclass. Native JSON consumers below
    # deliberately require plain dictionaries; preserve duplicate-key rejection
    # at every object boundary without leaking the resource-only container type.
    return json.loads(Path(path).read_bytes(), object_pairs_hook=lambda pairs: dict(strict.unique_pairs(pairs)),
                      parse_constant=strict.reject_constant)


def inspect_foundation(value, capture, binding):
    mode = 'capture-arguments' if capture else 'no-override'
    expected = ['-qa-probe-mode', mode]
    if capture:
        expected += ['-AppleLanguages', '(ar)', '-AppleLocale', 'ar_SA']
    require(type(value) is dict and type(value.get('schema')) is int and value['schema'] == 1 and
            value.get('mode') == mode, 'Actual Foundation schema/mode')
    args = value.get('arguments')
    require(type(args) is list and len(args) == len(expected) + 1 and args[1:] == expected,
            'Actual Foundation arguments differ from the declared no-override/capture path')
    require(value.get('sourceBinding') == binding, 'Exact unchanged compiled product-source binding')
    for key in ('locale', 'autoupdatingLocale', 'currentCalendar', 'autoupdatingCalendar'):
        require(type(value.get(key)) is str and bool(value[key]), 'Missing actual native ' + key)
    for key in ('preferredLanguages', 'bundlePreferredLocalizations'):
        require(type(value.get(key)) is list and value[key] and all(type(v) is str and v for v in value[key]),
                'Missing actual native language list: ' + key)
    rows = value.get('rows')
    require(type(rows) is list and len(rows) == 4 and all(type(r) is dict for r in rows) and
            [r.get('monthKey') for r in rows] == ['2026-11', '2026-10', '2026-09', '2026-08'],
            'Actual product month coverage')
    for row in rows:
        require(type(row.get('sectionYear')) is int and row['sectionYear'] == 2026 and
                type(row.get('actualMonthTextTitle')) is str and bool(row['actualMonthTextTitle']) and
                type(row.get('formatterCalendar')) is str and bool(row['formatterCalendar']),
                'Actual product MonthText fields')
    def year_matches(title):
        text = ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in title)
        return re.search(r'(?<![0-9])2026(?![0-9])', text) is not None and 'هـ' not in title
    return {
        'technical_observation': 'PASS', 'actual_locale': value['locale'],
        'actual_autoupdating_locale': value['autoupdatingLocale'],
        'exact_ar_ar_SA': value['locale'] == 'ar_SA' and value['autoupdatingLocale'] == 'ar_SA' and
            value['preferredLanguages'][0] == 'ar' and value['bundlePreferredLocalizations'][0] == 'ar',
        'current_calendar': value['currentCalendar'],
        'formatter_calendars': [r['formatterCalendar'] for r in rows],
        'actual_month_titles': [r['actualMonthTextTitle'] for r in rows],
        'effective_gregorian_with_consistent_years': value['currentCalendar'] == 'gregorian' and
            value['autoupdatingCalendar'] == 'gregorian' and all(
                r['formatterCalendar'] == 'gregorian' and year_matches(r['actualMonthTextTitle']) for r in rows),
        'galeriq_month_pixels': 'NOT RUN',
    }


def inspect_summary(value, udid):
    counts = {'totalTestCount': 1, 'passedTests': 1, 'failedTests': 0, 'skippedTests': 0, 'expectedFailures': 0}
    require(type(value) is dict and value.get('result') == 'Passed' and all(
        type(value.get(k)) is int and value[k] == v for k, v in counts.items()),
        'Exactly one real passed/no-fail/no-skip phase test required')
    configs = value.get('devicesAndConfigurations')
    require(type(configs) is list and len(configs) == 1 and
            configs[0].get('device', {}).get('deviceId') == udid and
            configs[0].get('device', {}).get('platform') == 'iOS Simulator', 'Exact native simulator configuration')
    return {k: value[k] for k in counts}


def inspect_selection(value, phase, ax, png):
    require(type(value) is dict and type(value.get('schema')) is int and value['schema'] == 1 and
            value.get('phase') == phase and value.get('identifier') == 'GREGORIAN_CALENDAR' and
            value.get('label') == 'الميلادي' and value.get('role') == 'Cell', 'Actual observed Gregorian Cell identity')
    for key in ('hittable', 'selectedBefore', 'selectedAfter', 'didTap', 'settingsEnvironmentIsEmpty'):
        require(type(value.get(key)) is bool, 'Strict actual selection boolean: ' + key)
    require(value['hittable'] and value['settingsEnvironmentIsEmpty'] and value.get('settingsArguments') == [],
            'Actual Settings no-override/hittable state')
    require(type(value.get('observedAt')) in (int, float) and math.isfinite(value['observedAt']) and value['observedAt'] > 0,
            'Actual native observation timestamp')
    if phase == 'after-selection':
        require(value['didTap'] is (not value['selectedBefore']), 'One user tap only when the observed Cell is not selected')
        if value['didTap']:
            start = value.get('tapStarted')
            require(type(start) in (int, float) and math.isfinite(start) and 0 < start <= value['observedAt'],
                    'Actual bounded tap timestamp')
        else:
            require(value.get('tapStarted') is None, 'No tap must have no tap-start receipt')
    elif phase == 'after-reboot':
        require(value['didTap'] is False and value.get('tapStarted') is None and
                value['selectedBefore'] is value['selectedAfter'], 'Reboot readback must not select any calendar')
    else:
        raise ValueError('Unknown selection phase')
    text = ax.decode('utf-8').split('Path to element:', 1)[0]
    matches = [line for line in text.splitlines() if re.search(
        r"^\s*Cell,.*identifier: 'GREGORIAN_CALENDAR', label: 'الميلادي'(?:,|$)", line)]
    require(len(matches) == 1 and bool(re.search(r'(?:, )Selected(?:,|$)', matches[0])) is value['selectedAfter'],
            'Actual saved native AX Cell selection disagrees with receipt')
    windows = re.findall(r'Window \(Main\),.*?\{\{0\.0, 0\.0\}, \{([0-9.]+), ([0-9.]+)\}\}', text)
    require(len(windows) == 1, 'Exactly one actual native Settings window')
    width, height = map(float, windows[0])
    frame = value.get('frame')
    require(type(frame) is dict and set(frame) == {'x', 'y', 'width', 'height'} and all(
        type(v) in (int, float) and math.isfinite(v) for v in frame.values()), 'Actual finite Cell frame')
    require(frame['x'] >= 0 and frame['y'] >= 0 and frame['width'] > 0 and frame['height'] > 0 and
            frame['x'] + frame['width'] <= width and frame['y'] + frame['height'] <= height,
            'Actual Gregorian Cell fully inside saved native window')
    require(png[:8] == b'\x89PNG\r\n\x1a\n' and len(png) > 33 and png[12:16] == b'IHDR', 'Actual native PNG header')
    w, h, depth, color = struct.unpack('>IIBB', png[16:26])
    require((w, h) == (int(width * 3), int(height * 3)) and depth == 8 and color in (2, 6),
            'Actual native Settings screenshot/window geometry')
    return {'observed_selection': value['selectedAfter'], 'did_tap': value['didTap'],
            'actual_ax_sha256': hashlib.sha256(ax).hexdigest(), 'actual_png_sha256': hashlib.sha256(png).hexdigest(),
            'source_visual': 'NOT RUN', 'effective_foundation_calendar': 'NOT RUN - independent Foundation result required'}


def globals_(udid, folder):
    from concept_a_locales import primary_apple_language
    values = {}
    for key in ('AppleLanguages', 'AppleLocale', 'AppleCalendar'):
        result = base.command('xcrun', 'simctl', 'spawn', udid, 'defaults', 'read', '-g', key,
                              log=folder / (key + '.log'), check=False, timeout=90)
        values[key] = {'exit': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
    base.save(folder / 'globals.json', values)
    require(values['AppleLanguages']['exit'] == 0 and values['AppleLocale']['exit'] == 0,
            'Actual language/locale globals unavailable; raw results retained')
    return {'actual': values,
            'exact_ar_ar_SA': primary_apple_language(values['AppleLanguages']['stdout']) == 'ar' and
                values['AppleLocale']['stdout'].strip() == 'ar_SA'}


def selected_attachment(folder, prefix, suffix, udid, test):
    manifest = load(folder / 'attachments/manifest.json')
    require(type(manifest) is list and len(manifest) == 1 and manifest[0].get('testIdentifier') == CLASS + '/' + test + '()',
            'One exact exported native test attachment group')
    matches = [r for r in manifest[0]['attachments'] if r.get('suggestedHumanReadableName', '').startswith(prefix + '_')
               and r.get('exportedFileName', '').endswith(suffix)]
    require(len(matches) == 1 and matches[0].get('deviceId') == udid, 'One exact native attachment for ' + prefix)
    name = matches[0]['exportedFileName']
    require(name == Path(name).name and '/' not in name and '\\' not in name and ':' not in name, 'Attachment path')
    path = folder / 'attachments' / name
    return path


def harvest_raw(udid, folder):
    """Retain raw post-input state before enforcing any success gate.

    These Documents may belong to an earlier launch if XCTest failed. Only a
    successful phase's exact same-phase attachment comparison can bind them.
    """
    report = {'status': 'RAW_ONLY; no native success assertion', 'globals_result': None,
              'documents': [], 'errors': [], 'documents_current_phase': 'UNPROVED until matching actual attachment'}
    try:
        report['globals_result'] = globals_(udid, folder)
    except Exception as error:
        report['errors'].append({'stage': 'raw-globals', 'error_type': type(error).__name__, 'error': str(error)})
    try:
        result = base.command('xcrun', 'simctl', 'get_app_container', udid, base.BUNDLE, 'data',
                              log=folder / 'container.log', timeout=90, check=False)
        require(result.returncode == 0 and result.stdout.strip(), 'Actual standalone data container unavailable')
        documents = Path(result.stdout.strip()) / 'Documents'
        for mode in ['no-override', 'capture-arguments']:
            name = 'foundation-' + mode + '.json'
            try:
                target = folder / name
                shutil.copyfile(documents / name, target)
                report['documents'].append({'file': name, 'bytes': target.stat().st_size, 'sha256': base.sha(target),
                                            'current_phase_binding': 'NOT RUN'})
            except Exception as error:
                report['errors'].append({'stage': 'raw-document', 'file': name,
                                        'error_type': type(error).__name__, 'error': str(error)})
    except Exception as error:
        report['errors'].append({'stage': 'raw-container', 'error_type': type(error).__name__, 'error': str(error)})
    base.save(folder / 'raw-harvest.json', report)
    return report


def phase(udid, config, output, binding, name, test):
    folder = output / name
    folder.mkdir()
    bundle = folder / 'calendar-ui.xcresult'
    try:
        try:
            run = base.command('xcodebuild', '-xctestrun', config, '-destination', 'id=' + udid,
                '-parallel-testing-enabled', 'NO', '-only-testing:CalendarProbeUITests/' + CLASS + '/' + test,
                '-resultBundlePath', bundle, 'CODE_SIGNING_ALLOWED=YES', 'CODE_SIGN_IDENTITY=-',
                'CODE_SIGNING_REQUIRED=YES', 'test-without-building', log=folder / 'test.log', timeout=1200, check=False)
        finally:
            harvested = harvest_raw(udid, folder)
        require(bundle.exists(), 'Actual phase xcresult missing')
        summary = base.command('xcrun', 'xcresulttool', 'get', 'test-results', 'summary', '--path', bundle,
                               log=folder / 'xctest-summary.log', check=False)
        base.command('xcrun', 'xcresulttool', 'export', 'attachments', '--path', bundle,
                     '--output-path', folder / 'attachments', log=folder / 'export.log', check=False)
        require(summary.returncode == 0, 'Actual native summary unreadable')
        counts = inspect_summary(json.loads(summary.stdout), udid)
        require(run.returncode == 0, 'Actual native phase failed; retained original attachments, globals and known Documents')
        foundation = {}
        for mode, override in [('no-override', False), ('capture-arguments', True)]:
            target = folder / ('foundation-' + mode + '.json')
            attached = selected_attachment(folder, name + '-foundation-' + mode, '.json', udid, test)
            require(load(attached) == load(target), 'Copied actual Foundation result is stale or differs from native attachment')
            foundation[mode] = inspect_foundation(load(target), override, binding)
        require(type(harvested['globals_result']) is dict, 'Actual same-phase globals were not readable; raw failures retained')
        result = {'phase': name, 'native_tests': counts, 'foundation': foundation, 'globals': harvested['globals_result']}
        if name != 'before-selection':
            selection = selected_attachment(folder, name + '-calendar-selection', '.json', udid, test)
            ax = selected_attachment(folder, name + '-Settings-selection-AX', '.txt', udid, test)
            png = selected_attachment(folder, name + '-Settings-selection', '.png', udid, test)
            result['selection'] = inspect_selection(load(selection), name, ax.read_bytes(), png.read_bytes())
            result['selection']['receipt_sha256'] = base.sha(selection)
        base.save(folder / 'phase.json', result)
        return result
    except Exception as error:
        # A timeout can leave a real bundle. Export it before main deletes only
        # this newly created disposable simulator. Do not relabel it Passed.
        if bundle.exists() and not (folder / 'attachments').exists():
            try:
                base.command('xcrun', 'xcresulttool', 'export', 'attachments', '--path', bundle,
                             '--output-path', folder / 'attachments', log=folder / 'failure-export.log', check=False)
            except Exception as export_error:
                (folder / 'failure-export-error.txt').write_text(str(export_error), encoding='utf-8')
        base.save(folder / 'phase-error.json', {'phase': name, 'status': 'FAIL',
            'error_type': type(error).__name__, 'error': str(error),
            'raw_harvest_sha256': base.sha(folder / 'raw-harvest.json') if (folder / 'raw-harvest.json').is_file() else None,
            'native_success': 'NOT ESTABLISHED', 'documents_current_phase': 'UNPROVED',
            'capture_use_authorized': False, 'apple_access': False})
        raise


def exact_workaround(phases):
    require(type(phases) is list and [p['phase'] for p in phases] == [p[0] for p in PHASES], 'Exact three native phases')
    for row in phases:
        require(row.get('native_tests') == {'totalTestCount': 1, 'passedTests': 1, 'failedTests': 0,
                'skippedTests': 0, 'expectedFailures': 0}, 'Each effective-setting phase needs its actual native test')
        require(set(row['foundation']) == {'no-override', 'capture-arguments'} and
                type(row['globals'].get('exact_ar_ar_SA')) is bool and all(
                    type(value.get('exact_ar_ar_SA')) is bool and
                    type(value.get('effective_gregorian_with_consistent_years')) is bool
                    for value in row['foundation'].values()), 'Exact observed modes and strict effective-setting gates')
        if row['phase'] != 'before-selection':
            require(type(row['selection'].get('observed_selection')) is bool, 'Actual native selected-state gate')
    return all(row['globals']['exact_ar_ar_SA'] and all(
        value['exact_ar_ar_SA'] for value in row['foundation'].values()) for row in phases) and all(
        row['selection']['observed_selection'] and all(v['effective_gregorian_with_consistent_years']
            for v in row['foundation'].values()) for row in phases[1:])


def main():
    scope = base.require_scope(os.environ)
    output = Path(os.environ['RUNNER_TEMP']) / 'calendar-probe'
    output.mkdir(exist_ok=False)
    base.save(output / 'scope.json', {**scope, 'diagnostic_mode': 'observed-user-selection'})
    udid = None
    try:
        head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=base.ROOT, text=True).strip()
        dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=base.ROOT, text=True).strip()
        require(head == scope['GITHUB_SHA'] and not dirty, 'Pinned clean diagnostic checkout')
        installed = base.command('xcrun', 'simctl', 'list', 'runtimes', '-j', log=output / 'runtimes.log')
        base.save(output / 'runtime.json', base.select_runtime(json.loads(installed.stdout)))
        config, binding = base.build(output, Path(os.environ['RUNNER_TEMP']),
            ui_source=base.HERE / 'CalendarUserSelectionUITests.swift')
        created = base.command('xcrun', 'simctl', 'create', 'GaleriQ supported calendar user selection',
            'com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro', base.RUNTIME,
            log=output / 'create.log', timeout=180).stdout.strip()
        require(re.fullmatch(r'[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}', created), 'Actual disposable UDID')
        udid = created
        base.command('xcrun', 'simctl', 'boot', udid, log=output / 'first-boot.log', timeout=180)
        base.command('xcrun', 'simctl', 'bootstatus', udid, '-b', log=output / 'first-bootstatus.log')
        base.command('xcrun', 'simctl', 'spawn', udid, 'defaults', 'write', '-g', 'AppleLanguages', '-array', 'ar',
                     log=output / 'write-language.log')
        base.command('xcrun', 'simctl', 'spawn', udid, 'defaults', 'write', '-g', 'AppleLocale', '-string', 'ar_SA',
                     log=output / 'write-locale.log')
        base.command('xcrun', 'simctl', 'shutdown', udid, log=output / 'setup-shutdown.log', timeout=180)
        base.command('xcrun', 'simctl', 'boot', udid, log=output / 'setup-reboot.log', timeout=180)
        base.command('xcrun', 'simctl', 'bootstatus', udid, '-b', log=output / 'setup-reboot-bootstatus.log')
        before = output / 'initial-globals'; before.mkdir()
        require(globals_(udid, before)['exact_ar_ar_SA'], 'Initial exact ar/ar_SA setup')
        results = []
        for index, (name, test) in enumerate(PHASES):
            if name == 'after-reboot':
                base.command('xcrun', 'simctl', 'shutdown', udid, log=output / 'selection-shutdown.log', timeout=180)
                base.command('xcrun', 'simctl', 'boot', udid, log=output / 'selection-reboot.log', timeout=180)
                base.command('xcrun', 'simctl', 'bootstatus', udid, '-b', log=output / 'selection-reboot-bootstatus.log')
            results.append(phase(udid, config, output, binding, name, test))
            base.save(output / ('progress-' + str(index + 1) + '.json'), {'phases': results, 'apple_access': False})
        base.save(output / 'result.json', {'schema': 1, 'status': 'DIAGNOSTIC_RECORDED', 'phases': results,
            'source_binding': binding, 'udid': udid, 'driver_sha256': base.sha(__file__),
            'ui_source_sha256': base.sha(base.HERE / 'CalendarUserSelectionUITests.swift'),
            'exact_locale_workaround': 'PASS' if exact_workaround(results) else 'FAIL',
            'scope': 'Observed disposable user setting only; real GaleriQ month source still NOT RUN',
            'recorded_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'settings_visual': 'NOT RUN', 'galeriq_month_pixels': 'NOT RUN', 'capture_use_authorized': False,
            'apple_access': False})
        return 0
    except Exception:
        (output / 'fatal.txt').write_text(traceback.format_exc(), encoding='utf-8')
        raise
    finally:
        if udid:
            base.command('xcrun', 'simctl', 'shutdown', udid, log=output / 'cleanup-shutdown.log', check=False, timeout=180)
            base.command('xcrun', 'simctl', 'delete', udid, log=output / 'cleanup-delete.log', check=False, timeout=180)


if __name__ == '__main__':
    import sys
    sys.path.insert(0, str(base.HERE.parent))
    raise SystemExit(main())
