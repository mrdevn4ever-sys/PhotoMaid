#!/usr/bin/env python3
"""One-shot installed-runtime inventory, no app build, simulator input or Apple account.

Externally prepared candidate. Do not consume any discovered label until the
actual retained resources are audited. This process never dispatches a workflow.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

import scan_photos_access_resources as scanner

BRANCH = 'hermes/store-concept-a-en'
WORKFLOW = 'GaleriQ Concept A - localized native sources'
RUNTIME = 'com.apple.CoreSimulator.SimRuntime.iOS-26-4'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require_scope(env):
    expected = {'GITHUB_EVENT_NAME': 'workflow_dispatch',
                'GITHUB_REF': 'refs/heads/' + BRANCH,
                'GITHUB_WORKFLOW': WORKFLOW,
                'REQUESTED_LOCALES': 'permission-resources',
                'REQUESTED_DEVICES': 'iphone-medium'}
    if any(env.get(key) != value for key, value in expected.items()):
        raise ValueError('Exact manual QA permission-resource request required')
    for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'):
        if not re.fullmatch(r'[1-9][0-9]*', env.get(key, '')):
            raise ValueError('Missing canonical positive run/attempt pin')
    if not re.fullmatch(r'[0-9a-f]{40}', env.get('GITHUB_SHA', '')):
        raise ValueError('Missing full source commit pin')
    return {key: env[key] for key in expected} | {
        key: env[key] for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_SHA')}


def select_runtime(installed):
    if type(installed) is not dict or type(installed.get('runtimes')) is not list:
        raise ValueError('Malformed actual simctl runtime inventory')
    rows = [row for row in installed['runtimes'] if type(row) is dict and
            row.get('identifier') == RUNTIME and row.get('isAvailable') is True and
            re.fullmatch(r'26\.4(?:\.[0-9]+)?', row.get('version', ''))]
    if len(rows) != 1:
        raise ValueError('Exactly one actual available iOS 26.4 runtime required')
    return rows[0]


def validate_label_provenance(labels, proof):
    if type(labels) is not dict or len(labels) < 2 or type(proof) is not dict or \
            proof.get('schema') != 1 or proof.get('source') != 'actual retained native SpringBoard AX':
        raise ValueError('Exact historical native label provenance required')
    rows = proof.get('bindings')
    if type(rows) is not list or len(rows) != len(labels) or not all(type(row) is dict for row in rows):
        raise ValueError('One exact native binding per observed label is required')
    if {row.get('language') for row in rows} != set(labels) or len({row.get('language') for row in rows}) != len(rows):
        raise ValueError('Native label binding coverage is incomplete or duplicated')
    for row in rows:
        language = row['language']
        if row.get('exact_native_label') != labels[language] or \
                type(row.get('line')) is not int or row['line'] < 1 or \
                not re.fullmatch(r'[0-9a-f]{64}', row.get('actual_ax_sha256', '')) or \
                not re.fullmatch(r'[0-9a-f]{40}', row.get('source_commit', '')) or \
                not all(re.fullmatch(r'[1-9][0-9]*', row.get(key, '')) for key in ('source_run', 'source_attempt')):
            raise ValueError('Native label binding has wrong label, hash or source pins')
        line = row.get('actual_ax_line', '')
        if type(line) is not str or not line.lstrip().startswith('Button,') or \
                not re.search(r"\blabel: '" + re.escape(labels[language]) + "'", line):
            raise ValueError('Native label must bind an actual text-bearing Button')
    return True


def retain_evidence(report, runtime_root, output):
    # Preserve the actual discovery before a later file-read/copy failure.
    with (output / 'resource-discovery.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
    try:
        retained = scanner.retain_resources(report, runtime_root, output / 'actual-resources')
    except (OSError, ValueError) as error:
        with (output / 'resource-retention-error.json').open('x', encoding='utf-8') as stream:
            json.dump({'status': 'FAIL', 'error_type': type(error).__name__,
                       'discovery_sha256': sha(output / 'resource-discovery.json'),
                       'capture_use_authorized': False}, stream, indent=2)
        raise
    with (output / 'resource-retention.json').open('x', encoding='utf-8') as stream:
        json.dump(retained, stream, indent=2)
    result = {'schema': 1, 'status': 'RESOURCE_MAP_READY_FOR_AUDIT' if
              report['resource_map_uniquely_bound'] and retained['status'] == 'COMPLETE' else 'PARTIAL_OR_UNBOUND',
              'discovery_sha256': sha(output / 'resource-discovery.json'),
              'retention_sha256': sha(output / 'resource-retention.json'),
              'native_permission_route': 'NOT RUN', 'capture_use_authorized': False}
    with (output / 'diagnostic-result.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
    return result


def main():
    scope = require_scope(os.environ)
    repo = Path(__file__).resolve().parents[3]
    # In the repository the wrapper is scripts/store/diagnostics/*.py. An
    # external unit test must call the pure functions, not this native entry.
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=repo, text=True).strip()
    if head != scope['GITHUB_SHA'] or dirty:
        raise ValueError('Actual checkout differs from pinned clean diagnostic source')
    output = Path(os.environ['RUNNER_TEMP']) / 'permission-resources'
    output.mkdir(parents=True, exist_ok=False)
    installed_raw = subprocess.check_output(['xcrun', 'simctl', 'list', 'runtimes', '-j'])
    (output / 'installed-runtimes.json').write_bytes(installed_raw)
    installed = json.loads(installed_raw)
    selected = select_runtime(installed)
    runtime_root = Path(selected['bundlePath']) / 'Contents/Resources/RuntimeRoot'
    labels_path = Path(__file__).with_name('observed-photos-access-labels.json')
    labels_raw = labels_path.read_bytes()
    labels = json.loads(labels_raw)
    (output / labels_path.name).write_bytes(labels_raw)
    provenance_path = labels_path.with_name('observed-photos-access-label-provenance.json')
    provenance_raw = provenance_path.read_bytes()
    validate_label_provenance(labels, json.loads(provenance_raw))
    (output / provenance_path.name).write_bytes(provenance_raw)
    report = scanner.discover(runtime_root, labels)
    report.update({'run_id': scope['GITHUB_RUN_ID'], 'run_attempt': scope['GITHUB_RUN_ATTEMPT'],
                   'capture_commit': head, 'branch': BRANCH,
                   'observed_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   'runtime': RUNTIME, 'runtime_version': selected['version'],
                   'runtime_build': selected.get('buildversion'),
                   'actual_runtimes_sha256': sha(output / 'installed-runtimes.json'),
                   'observed_labels_sha256': sha(labels_path),
                   'observed_labels_provenance_sha256': sha(provenance_path),
                   'strict_resource_io_sha256': sha(Path(scanner.strict.__file__)),
                   'scanner_sha256': sha(Path(scanner.__file__)), 'driver_sha256': sha(__file__),
                   'scope_binding': scope, 'galeriq_build': 'NOT RUN',
                   'native_capture': 'NOT RUN', 'native_permission_route': 'NOT RUN',
                   'apple_access': False})
    result = retain_evidence(report, runtime_root, output)
    print(json.dumps({key: report[key] for key in ('status', 'actual_resource_files',
          'parsed_resource_files', 'distinct_complete_groups', 'resource_scan_complete',
          'resource_map_uniquely_bound', 'native_permission_route', 'apple_access')}, indent=2))
    return 0 if result['status'] == 'RESOURCE_MAP_READY_FOR_AUDIT' else 2


if __name__ == '__main__':
    raise SystemExit(main())
