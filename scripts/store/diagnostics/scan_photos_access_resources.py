#!/usr/bin/env python3
"""Read installed Photos permission string resources, never changes TCC/UI.

Pending native diagnostic helper, staged OUTSIDE the repository. An exact
resource discovery is not proof of a displayed/tapped system button. No map may
be consumed until actual runtime output and native AX are independently checked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import subprocess
import time
from xml.parsers.expat import ExpatError
import strict_resource_io as strict

SUFFIXES = {'.strings', '.stringsdict', '.loctable'}
MARKER = '<ACTUAL_RESOURCE_LOCALE>'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def leaves(value, pointer=()):
    pending = [(value, pointer)]
    while pending:
        node, at = pending.pop()
        if len(at) > strict.MAX_DEPTH:
            raise ValueError('Resource leaf depth exceeds parser budget')
        if isinstance(node, dict):
            pending.extend((child, at + (key,)) for key, child in reversed(list(node.items())) if type(key) is str)
        elif type(node) is list:
            pending.extend((child, at + (index,)) for index, child in reversed(list(enumerate(node))))
        elif type(node) is str:
            yield at, node


def table(path):
    return strict.table(path)


def snapshot(path):
    return strict.snapshot(path)


def pattern(relative, pointer, language):
    parts = list(Path(relative).parts)
    file_indices = [i for i, p in enumerate(parts) if p == language + '.lproj']
    key_indices = [i for i, p in enumerate(pointer) if p == language]
    # Never infer a locale from a substring or a resource's English text.
    if len(file_indices) + len(key_indices) != 1:
        return None
    keys = list(pointer)
    if file_indices:
        parts[file_indices[0]] = MARKER + '.lproj'
    else:
        keys[key_indices[0]] = MARKER
    return tuple(parts), tuple(keys)


def match_locale(candidate, relative, pointer):
    file_pattern, key_pattern = candidate
    parts = Path(relative).parts
    if len(parts) != len(file_pattern) or len(pointer) != len(key_pattern):
        return None
    observed = []
    for expected, actual in zip(file_pattern, parts):
        if expected == MARKER + '.lproj':
            if not actual.endswith('.lproj') or not strict.LOCALE.fullmatch(actual[:-6]):
                return None
            observed.append(actual[:-6])
        elif actual != expected:
            return None
    for expected, actual in zip(key_pattern, pointer):
        if expected == MARKER:
            if type(actual) is not str or not strict.LOCALE.fullmatch(actual):
                return None
            observed.append(actual)
        elif type(actual) is not type(expected) or actual != expected:
            return None
    return observed[0] if len(observed) == 1 else None


def discover(runtime_root, anchors, max_seconds=2400):
    if type(anchors) is not dict or len(anchors) < 2 or not all(
            type(language) is str and language and type(label) is str and label for language, label in anchors.items()):
        raise ValueError('At least two distinct observed native-language labels required')
    if len(set(anchors.values())) != len(anchors):
        raise ValueError('Anchor labels must distinguish their observed languages')
    if type(max_seconds) not in (int, float) or not 0 < max_seconds <= 2700:
        raise ValueError('A bounded positive scan duration is required')
    deadline = time.monotonic() + max_seconds
    files, traversal_errors = strict.resource_files(runtime_root, SUFFIXES, deadline)
    hits, errors, parsed, first_hashes = {}, [], 0, {}
    for path in files:
        relative = path.relative_to(runtime_root).as_posix()
        if time.monotonic() >= deadline:
            errors.append({'resource': relative, 'error_type': 'ScanBudgetExceeded', 'phase': 'discovery'})
            break
        try:
            value, digest = snapshot(path)
            observed = list(leaves(value))
        except (ValueError, OSError, subprocess.SubprocessError, ExpatError, RecursionError) as error:
            errors.append({'resource': relative, 'error_type': type(error).__name__, 'phase': 'discovery'})
            continue
        parsed += 1
        first_hashes[relative] = digest
        for pointer, text in observed:
            for language, label in anchors.items():
                if text != label:
                    continue
                candidate = pattern(relative, pointer, language)
                if candidate is not None:
                    hits.setdefault(candidate, {}).setdefault(language, []).append({
                        'resource': relative, 'json_pointer': list(pointer), 'value': text,
                        'resource_sha256': digest})
        if time.monotonic() >= deadline:
            errors.append({'resource': relative, 'error_type': 'ScanBudgetExceeded', 'phase': 'discovery-finished'})
            break
    candidates = [key for key, langs in hits.items() if set(langs) == set(anchors) and
        all(len(rows) == 1 for rows in langs.values())]
    result = {'schema': 2, 'status': 'NOT_DISCOVERED' if len(candidates) != 1 else 'RESOURCE_GROUP_DISCOVERED',
        'scope': 'Read-only installed runtime resource inventory; not permission UI or effective authorization',
        'actual_resource_files': len(files), 'parsed_resource_files': parsed, 'parse_errors': errors,
        'resource_count_scope': 'Inventoried regular resources; not a total when traversal is incomplete',
        'traversal_errors': traversal_errors,
        'distinct_complete_groups': len(candidates), 'actual_anchor_labels': anchors, 'groups': [],
        'anchor_hit_groups': [{'resource_pattern':list(key[0]), 'key_pattern':list(key[1]),
            'anchor_bindings':value} for key,value in hits.items()],
        'native_permission_ax': 'NOT RUN', 'effective_full_photos_access': 'NOT RUN',
        'capture_use_authorized': False, 'apple_account_or_network_access': False}
    for candidate in candidates:
        rows = []
        for path in files:
            relative = path.relative_to(runtime_root).as_posix()
            # Only the exact candidate file family can contribute a value.
            if len(Path(relative).parts) != len(candidate[0]) or any(
                    actual != expected for actual, expected in zip(Path(relative).parts, candidate[0])
                    if expected != MARKER + '.lproj'):
                continue
            if time.monotonic() >= deadline:
                errors.append({'resource': relative, 'error_type': 'ScanBudgetExceeded', 'phase': 'candidate-values'})
                break
            try:
                value, digest = snapshot(path)
                if first_hashes.get(relative) != digest:
                    raise ValueError('Runtime resource changed between observations')
                observed = list(leaves(value))
            except (ValueError, OSError, subprocess.SubprocessError, ExpatError, RecursionError) as error:
                errors.append({'resource': relative, 'error_type': type(error).__name__, 'phase': 'candidate-values'})
                continue
            for pointer, text in observed:
                language = match_locale(candidate, relative, pointer)
                if language is not None:
                    rows.append({'resource_locale': language, 'resource': relative,
                        'json_pointer': list(pointer), 'value': text, 'resource_sha256': digest})
            if time.monotonic() >= deadline:
                errors.append({'resource': relative, 'error_type': 'ScanBudgetExceeded', 'phase': 'candidate-values-finished'})
                break
        result['groups'].append({'resource_pattern': list(candidate[0]), 'key_pattern': list(candidate[1]),
            'anchor_bindings': hits[candidate], 'actual_resource_values': rows,
            'duplicate_resource_locales': sorted({r['resource_locale'] for r in rows
                if sum(x['resource_locale'] == r['resource_locale'] for x in rows) != 1})})
    # A complete-looking group in a partial scan is not unique evidence: an
    # unread resource could contain another group or a required locale value.
    if time.monotonic() >= deadline and not any(row['error_type'] == 'ScanBudgetExceeded' for row in errors + traversal_errors):
        errors.append({'resource': 'System/Library', 'error_type': 'ScanBudgetExceeded', 'phase': 'final-completeness'})
    result['budget_exhausted'] = any(row['error_type'] == 'ScanBudgetExceeded' for row in errors + traversal_errors)
    result['resource_scan_complete'] = not errors and not traversal_errors
    result['resource_map_uniquely_bound'] = result['resource_scan_complete'] and len(candidates) == 1 and not any(
        group['duplicate_resource_locales'] for group in result['groups'])
    if not result['resource_scan_complete'] and candidates:
        result['status'] = 'RESOURCE_GROUP_PARTIAL'
    elif candidates and not result['resource_map_uniquely_bound']:
        result['status'] = 'NOT_DISCOVERED'
    return result


def retain_resources(report, runtime_root, output, max_seconds=300):
    """Retain readable resources individually, with explicit unavailable bytes."""
    if type(max_seconds) not in (int, float) or not 0 < max_seconds <= 300:
        raise ValueError('Bounded positive retention duration required')
    if output.exists():
        raise ValueError('Retained resource output must be a new immutable directory')
    # A row array is not a group array. Silently defaulting missing fields to
    # [] used to turn that real adapter mistake into COMPLETE with zero files.
    if not isinstance(report, dict) or any(type(report.get(key)) is not list
            for key in ('groups', 'anchor_hit_groups', 'parse_errors')):
        raise ValueError('Retention report requires group/error arrays')
    expected = {}
    for group in report['groups'] + report['anchor_hit_groups']:
        if not isinstance(group, dict) or not (
                'actual_resource_values' in group or 'anchor_bindings' in group) or \
                'resource' in group or 'resource_sha256' in group:
            raise ValueError('Invalid retention group shape; wrap actual resource rows in a group')
        rows = group.get('actual_resource_values', [])
        bindings = group.get('anchor_bindings', {})
        if type(rows) is not list or not isinstance(bindings, dict) or any(
                type(key) is not str or not key or type(values) is not list
                for key, values in bindings.items()):
            raise ValueError('Invalid retention group rows or anchor bindings')
        rows = rows + [row for values in bindings.values() for row in values]
        for row in rows:
            if not isinstance(row, dict) or type(row.get('resource')) is not str or \
                    type(row.get('resource_sha256')) is not str or not re.fullmatch(
                        r'[0-9a-f]{64}', row['resource_sha256']):
                raise ValueError('Invalid actual resource row/hash')
            relative, digest = row['resource'], row['resource_sha256']
            if relative in expected and expected[relative] != digest:
                raise ValueError('One runtime resource changed between observations')
            expected[relative] = digest
    for error in report['parse_errors']:
        if not isinstance(error, dict) or type(error.get('resource')) is not str:
            raise ValueError('Invalid retention parse-error resource')
        expected.setdefault(error['resource'], None)
    if not expected:
        raise ValueError('No actual resource bytes requested; empty retention is not COMPLETE evidence')
    for relative in expected:
        rel = Path(relative)
        if relative != rel.as_posix() or rel.is_absolute() or '..' in rel.parts or not rel.parts or \
                rel.parts[:2] != ('System','Library'):
            raise ValueError('Unsafe actual runtime resource path: ' + relative)
    output.mkdir(parents=True)
    records, unavailable = [], []
    deadline = time.monotonic() + max_seconds
    for relative,digest in sorted(expected.items()):
        target = output / relative
        try:
            if time.monotonic() >= deadline:
                raise TimeoutError('Retention budget exceeded')
            source = runtime_root / relative
            if source.is_symlink() or not source.resolve().is_relative_to(runtime_root.resolve()):
                raise ValueError('Unsafe resource resolution')
            if source.stat().st_size > strict.MAX_BYTES:
                raise ValueError('Resource exceeds bounded retention size')
            raw = source.read_bytes()
            if len(raw) > strict.MAX_BYTES:
                raise ValueError('Resource grew beyond bounded retention size')
            actual = hashlib.sha256(raw).hexdigest()
            if digest is not None and actual != digest:
                raise ValueError('Actual resource bytes changed after discovery')
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as stream:
                stream.write(raw)
            if sha(target) != actual:
                raise ValueError('Retained runtime resource byte mismatch')
            if time.monotonic() >= deadline:
                raise TimeoutError('Retention completed outside its budget')
            records.append({'file':relative,'bytes':len(raw),'sha256':actual})
        except (ValueError, OSError) as error:
            failed = {'resource':relative,'error_type':type(error).__name__,
                'expected_sha256':digest,'bytes_retained':None,'verified':False}
            # Preserve and describe partial bytes honestly; never silently
            # declare an interrupted copy absent while it remains on disk.
            try:
                failed['bytes_retained'] = target.exists()
                if failed['bytes_retained']:
                    failed['retained_bytes'] = target.stat().st_size
                    failed['retained_sha256'] = sha(target)
            except OSError as inspection_error:
                failed['inspection_error'] = type(inspection_error).__name__
            unavailable.append(failed)
    if time.monotonic() >= deadline and not any(row['error_type'] == 'TimeoutError' for row in unavailable):
        unavailable.append({'resource':'System/Library','error_type':'TimeoutError',
                            'phase':'final-completeness','bytes_retained':None,'verified':False})
    manifest = {'schema':2,'status':'PARTIAL' if unavailable else 'COMPLETE',
        'scope':'Actual installed runtime resource bytes only; no UI or authorization claim',
        'files':records,'file_count':len(records),'unavailable':unavailable,'capture_use_authorized':False}
    with (output/'manifest.json').open('x',encoding='utf-8') as stream:
        json.dump(manifest,stream,ensure_ascii=False,indent=2)
    return {'root':output.name,'status':manifest['status'],'file_count':len(records),
        'unavailable_count':len(unavailable),'manifest_sha256':sha(output/'manifest.json')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--observed-labels', type=Path, required=True,
        help='JSON with language->exact native AX labels; bind its diagnostic provenance separately')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--retain-resources', type=Path,
        help='New task-owned directory for hash-verified actual candidate/partial/error resource bytes')
    args = parser.parse_args()
    installed = json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', 'runtimes', '-j']))
    selected, = [r for r in installed['runtimes'] if r.get('identifier') == args.runtime and r.get('isAvailable')]
    root = Path(selected['bundlePath']) / 'Contents/Resources/RuntimeRoot'
    report = discover(root, json.loads(args.observed_labels.read_text(encoding='utf-8')))
    report.update({'runtime': args.runtime, 'runtime_version': selected.get('version'),
        'runtime_build': selected.get('buildversion'), 'observed_labels_sha256': sha(args.observed_labels)})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    retained = None
    if args.retain_resources is not None:
        retained = retain_resources(report, root, args.retain_resources)
        with args.output.with_suffix('.retention.json').open('x', encoding='utf-8') as stream:
            json.dump(retained, stream, indent=2)
    print(json.dumps({k:report[k] for k in ('status','actual_resource_files','parsed_resource_files','distinct_complete_groups')},indent=2))
    return 0 if report['resource_map_uniquely_bound'] and (retained is None or retained['status'] == 'COMPLETE') else 2


if __name__ == '__main__':
    raise SystemExit(main())
