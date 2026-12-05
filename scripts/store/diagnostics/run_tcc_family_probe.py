#!/usr/bin/env python3
"""Exact installed initial-Photos TCC resource family, never a permission UI map.

This is a separate scoped inventory, not a successful rerun of a partial global
discovery. Keep that discovery and all its competing candidates unchanged.
Resource folder names are literal; this helper never invents language aliases.
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import stat
import subprocess
import time
import traceback
from xml.parsers.expat import ExpatError

import run_permission_resource_probe as broad
import scan_photos_access_resources as scanner
import strict_resource_io as strict

FAMILY = Path('System/Library/PrivateFrameworks/TCC.framework')
INITIAL = 'REQUEST_ACCESS_FULL_kTCCServicePhotos_FULL'
REMINDER = 'REMINDER_REQUEST_ACCESS_ALLOW_kTCCServicePhotos'
TASK = 'permission-tcc-family'


def require_scope(env):
    # Reuse the exact same manual/ref/run pins, without admitting the old task.
    if env.get('REQUESTED_LOCALES') != TASK:
        raise ValueError('Exact manual TCC-family diagnostic request required')
    scope = broad.require_scope({**env, 'REQUESTED_LOCALES': 'permission-resources'})
    return {**scope, 'REQUESTED_LOCALES': TASK}


def enumerate_family(runtime_root, deadline):
    """Classify every entry; never hide stat/scandir errors or follow symlinks."""
    root = runtime_root / FAMILY
    files, locales, errors = [], [], []

    def error(path, kind):
        errors.append({'resource': path.relative_to(runtime_root).as_posix(),
                       'error_type': kind, 'phase': 'exact-family-traversal'})

    for length in range(1, len(FAMILY.parts) + 1):
        parent = runtime_root.joinpath(*FAMILY.parts[:length])
        try:
            mode = parent.lstat().st_mode
            if not stat.S_ISDIR(mode) or stat.S_ISLNK(mode):
                raise ValueError('Exact family path is not a regular directory')
        except (ValueError, OSError) as failure:
            error(parent, type(failure).__name__)
            return files, locales, errors
    pending = [root]
    while pending:
        directory = pending.pop()
        if time.monotonic() >= deadline:
            error(directory, 'ScanBudgetExceeded')
            break
        try:
            with os.scandir(directory) as entries:
                names = sorted(entry.name for entry in entries)
        except OSError as failure:
            error(directory, type(failure).__name__)
            continue
        for name in names:
            path = directory / name
            if time.monotonic() >= deadline:
                error(path, 'ScanBudgetExceeded')
                pending.clear()
                break
            try:
                mode = path.lstat().st_mode
            except OSError as failure:
                error(path, type(failure).__name__)
                continue
            if stat.S_ISLNK(mode):
                error(path, 'UnvisitedSymlink')
            elif stat.S_ISDIR(mode):
                if path.suffix == '.lproj':
                    locale = path.name[:-6]
                    if path.parent != root or not strict.LOCALE.fullmatch(locale):
                        error(path, 'UnprovedLocaleDirectory')
                    else:
                        locales.append(locale)
                pending.append(path)
            elif path.suffix in scanner.SUFFIXES:
                if stat.S_ISREG(mode):
                    files.append(path)
                else:
                    error(path, 'UnvisitedNonregularResource')
    return sorted(files), sorted(locales), errors


def inventory(runtime_root, anchors, max_seconds=180):
    if type(max_seconds) not in (int, float) or not 0 < max_seconds <= 300:
        raise ValueError('Bounded positive exact-family inventory duration required')
    if type(anchors) is not dict or len(anchors) < 2 or not all(
            type(k) is str and strict.LOCALE.fullmatch(k) and type(v) is str and v for k, v in anchors.items()) or \
            len(set(anchors.values())) != len(anchors):
        raise ValueError('At least two distinct actual native-language anchors required')
    deadline = time.monotonic() + max_seconds
    files, locales, traversal = enumerate_family(runtime_root, deadline)
    rows, resources, photos_values, errors, alternatives = [], [], [], [], []
    for path in files:
        relative = path.relative_to(runtime_root).as_posix()
        if time.monotonic() >= deadline:
            errors.append({'resource': relative, 'error_type': 'ScanBudgetExceeded', 'phase': 'exact-family-values'})
            break
        try:
            value, digest = strict.snapshot(path)
            resources.append({'resource': relative, 'resource_sha256': digest})
            parts = path.relative_to(runtime_root / FAMILY).parts
            exact = len(parts) == 2 and parts[0].endswith('.lproj') and \
                strict.LOCALE.fullmatch(parts[0][:-6]) and parts[1] == 'Localizable.strings'
            for pointer, text in scanner.leaves(value):
                if INITIAL in pointer and not (exact and pointer == (INITIAL,)):
                    alternatives.append({'resource': relative, 'json_pointer': list(pointer),
                                         'value': text, 'resource_sha256': digest})
            if exact:
                if not isinstance(value, dict) or any(type(value.get(key)) is not str or not value[key]
                                                     for key in (INITIAL, REMINDER)):
                    raise ValueError('Initial Photos and reminder keys must be distinct nonempty string entries')
                locale = parts[0][:-6]
                row = {'resource_locale': locale, 'resource': relative, 'resource_sha256': digest,
                       'json_pointer': [INITIAL], 'value': value[INITIAL],
                       'reminder_pointer': [REMINDER], 'reminder_value': value[REMINDER]}
                rows.append(row)
                photos_values.extend({'resource_locale': locale, 'resource': relative,
                    'resource_sha256': digest, 'json_pointer': [key], 'value': text}
                    for key, text in value.items() if 'kTCCServicePhotos' in key and type(text) is str)
        except (ValueError, OSError, subprocess.SubprocessError, ExpatError, RecursionError) as failure:
            errors.append({'resource': relative, 'error_type': type(failure).__name__, 'phase': 'exact-family-values'})
    if time.monotonic() >= deadline:
        errors.append({'resource': FAMILY.as_posix(), 'error_type': 'ScanBudgetExceeded', 'phase': 'final-completeness'})
    by_locale = {row['resource_locale']: row for row in rows}
    coverage = bool(locales) and len(locales) == len(set(locales)) and \
        len(rows) == len(by_locale) and set(by_locale) == set(locales)
    anchors_bound = all(language in by_locale and by_locale[language]['value'] == label for language, label in anchors.items())
    different = [row['resource_locale'] for row in rows if row['value'] != row['reminder_value']]
    complete = not traversal and not errors and len(resources) == len(files)
    semantic = complete and coverage and anchors_bound and bool(different) and not alternatives
    return {'schema': 1, 'status': 'EXACT_FAMILY_READY_FOR_AUDIT' if semantic else 'PARTIAL_OR_UNBOUND',
            'scope': 'Only literal TCC.framework resource family; not global discovery or permission UI proof',
            'family': FAMILY.as_posix(), 'initial_photos_key': INITIAL, 'reminder_key': REMINDER,
            'actual_resource_file_count': len(files), 'resource_files': resources,
            'actual_locale_directories': locales, 'initial_photos_values': rows,
            'all_photos_semantic_values': photos_values, 'alternative_initial_key_locations': alternatives,
            'actual_anchor_labels': anchors, 'anchors_bound': anchors_bound,
            'reminder_substitution_negative_locales': different, 'literal_locale_coverage_complete': coverage,
            'scoped_scan_complete': complete, 'exact_family_semantically_bound': semantic,
            'traversal_errors': traversal, 'parse_errors': errors,
            'global_scan_complete': False, 'global_scan_status': 'Historical partial broad scan unchanged',
            'language_alias_resolution': 'NOT RUN; no fallback/alias inferred',
            'native_permission_route': 'NOT RUN', 'effective_full_photos_access': 'NOT RUN',
            'capture_use_authorized': False, 'apple_access': False}


def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)


def main():
    scope = require_scope(os.environ)
    root = Path(__file__).resolve().parents[3]
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=root, text=True).strip()
    if head != scope['GITHUB_SHA'] or dirty:
        raise ValueError('Actual exact-family checkout differs from pinned clean source')
    output = Path(os.environ['RUNNER_TEMP']) / TASK
    output.mkdir(exist_ok=False)
    save(output / 'scope.json', scope)
    raw = subprocess.check_output(['xcrun', 'simctl', 'list', 'runtimes', '-j'])
    (output / 'installed-runtimes.json').write_bytes(raw)
    runtime = broad.select_runtime(json.loads(raw))
    labels_path = Path(__file__).with_name('observed-photos-access-labels.json')
    proof_path = labels_path.with_name('observed-photos-access-label-provenance.json')
    labels, proof = json.loads(labels_path.read_bytes()), json.loads(proof_path.read_bytes())
    broad.validate_label_provenance(labels, proof)
    for path in (labels_path, proof_path):
        (output / path.name).write_bytes(path.read_bytes())
    runtime_root = Path(runtime['bundlePath']) / 'Contents/Resources/RuntimeRoot'
    report = inventory(runtime_root, labels)
    report.update({'scope_binding': scope, 'runtime': runtime,
        'observed_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'installed_runtime_inventory_sha256': broad.sha(output / 'installed-runtimes.json'),
        'observed_labels_sha256': broad.sha(labels_path), 'observed_labels_provenance_sha256': broad.sha(proof_path),
        'driver_sha256': broad.sha(__file__), 'strict_resource_io_sha256': broad.sha(Path(strict.__file__)),
        'galeriq_build': 'NOT RUN', 'native_capture': 'NOT RUN'})
    save(output / 'exact-family-inventory.json', report)
    # A retention-only adapter, not an invented broad-discovery approval.
    retained = scanner.retain_resources({'groups': [{'actual_resource_values': report['resource_files']}],
        'anchor_hit_groups': [], 'parse_errors': report['parse_errors']}, runtime_root, output / 'actual-resources')
    save(output / 'resource-retention.json', retained)
    save(output / 'result.json', {'status': report['status'], 'retention': retained,
        'inventory_sha256': broad.sha(output / 'exact-family-inventory.json'),
        'capture_use_authorized': False, 'native_permission_route': 'NOT RUN', 'apple_access': False})
    print(json.dumps({key: report[key] for key in ('status', 'scoped_scan_complete',
        'exact_family_semantically_bound', 'language_alias_resolution', 'capture_use_authorized')}, indent=2))
    return 0 if report['exact_family_semantically_bound'] and retained['status'] == 'COMPLETE' else 2


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        # No environment dump or account data; retain the actual local failure.
        output = Path(os.environ['RUNNER_TEMP']) / TASK
        if output.is_dir():
            with (output / 'fatal.txt').open('x', encoding='utf-8') as stream:
                stream.write(traceback.format_exc())
        raise
