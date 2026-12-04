"""Negative boundary controls on synthetic resources, never native approval."""
from copy import deepcopy
import json
import itertools
import os
from pathlib import Path
import plistlib
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import scan_photos_access_resources as scan
import strict_resource_io as strict
import run_permission_resource_probe as probe

ANCHORS = {'ar': 'AR-SYNTHETIC-ONLY', 'ja': 'JA-SYNTHETIC-ONLY'}
SCRATCH = Path(os.environ.get('GALERIQ_RESOURCE_TEST_SCRATCH') or
    os.environ.get('TMPDIR') or tempfile.gettempdir()) / 'galeriq-resource-boundaries'
SCRATCH.mkdir(parents=True, exist_ok=True)


class ResourceBoundaryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='resource-boundary-', dir=SCRATCH)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'System/Library').mkdir(parents=True)

    def resource(self, relative, raw):
        path = self.root / 'System/Library' / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return path

    def pair(self):
        for language, text in ANCHORS.items():
            self.resource('Frameworks/Unit.framework/' + language + '.lproj/Localizable.strings',
                          plistlib.dumps({'exact.key': text}))

    def test_directory_traversal_error_prevents_false_uniqueness(self):
        self.pair()
        missing = self.root / 'System/Library/Unvisited'
        missing.mkdir()
        real = strict.os.scandir
        def with_error(path):
            if Path(path) == missing:
                raise PermissionError(13, 'SYNTHETIC', str(missing))
            return real(path)
        with patch.object(strict.os, 'scandir', side_effect=with_error):
            result = scan.discover(self.root, ANCHORS)
        self.assertEqual(result['distinct_complete_groups'], 1)
        self.assertEqual(result['status'], 'RESOURCE_GROUP_PARTIAL')
        self.assertFalse(result['resource_scan_complete'])
        self.assertFalse(result['resource_map_uniquely_bound'])
        self.assertEqual(result['traversal_errors'][0]['error_type'], 'PermissionError')

    def test_lstat_error_is_not_silently_omitted(self):
        self.pair()
        path = self.resource('Frameworks/Unit.framework/en.lproj/Other.strings', plistlib.dumps({'unit': 'only'}))
        real = Path.lstat
        def unreadable(value, *args, **kwargs):
            if value == path:
                raise PermissionError(13, 'SYNTHETIC', str(path))
            return real(value, *args, **kwargs)
        with patch.object(Path, 'lstat', unreadable):
            result = scan.discover(self.root, ANCHORS)
        self.assertFalse(result['resource_scan_complete'])
        self.assertFalse(result['resource_map_uniquely_bound'])
        self.assertEqual(result['traversal_errors'][0]['error_type'], 'PermissionError')

    def test_unreadable_resource_does_not_discard_other_retained_bytes(self):
        self.pair()
        result = scan.discover(self.root, ANCHORS)
        path = self.root / result['groups'][0]['actual_resource_values'][0]['resource']
        real = Path.read_bytes
        def unreadable(value):
            if value == path:
                raise PermissionError('SYNTHETIC unavailable bytes')
            return real(value)
        with patch.object(Path, 'read_bytes', unreadable):
            retained = scan.retain_resources(result, self.root, self.root / 'retained')
        manifest = json.loads((self.root / 'retained/manifest.json').read_text(encoding='utf-8'))
        self.assertEqual((retained['status'], retained['file_count'], retained['unavailable_count']), ('PARTIAL', 1, 1))
        self.assertEqual(manifest['unavailable'][0]['error_type'], 'PermissionError')
        self.assertFalse(manifest['capture_use_authorized'])

    def test_driver_preserves_discovery_before_fatal_retention_failure(self):
        self.pair()
        report = scan.discover(self.root, ANCHORS)
        output = self.root / 'output'; output.mkdir()
        with patch.object(probe.scanner, 'retain_resources', side_effect=PermissionError('SYNTHETIC')):
            with self.assertRaises(PermissionError):
                probe.retain_evidence(report, self.root, output)
        self.assertEqual(json.loads((output / 'resource-discovery.json').read_text(encoding='utf-8')), report)
        error = json.loads((output / 'resource-retention-error.json').read_text(encoding='utf-8'))
        self.assertEqual(error['discovery_sha256'], probe.sha(output / 'resource-discovery.json'))
        self.assertFalse((output / 'diagnostic-result.json').exists())

    def test_duplicate_xml_keys_are_rejected_before_fallback(self):
        raw = b'<?xml version="1.0"?><plist version="1.0"><dict><key>same</key><string>one</string><key>same</key><string>two</string></dict></plist>'
        path = self.resource('Frameworks/Unit.framework/en.lproj/Duplicate.strings', raw)
        with patch.object(strict.subprocess, 'run') as called, self.assertRaises(strict.DuplicateKeyError):
            scan.table(path)
        called.assert_not_called()

    def test_duplicate_json_keys_are_rejected(self):
        path = self.resource('Frameworks/Unit.framework/Localizable.loctable', b'{"ar":{"same":"one","same":"two"}}')
        with self.assertRaises(strict.DuplicateKeyError):
            scan.table(path)

    def test_duplicate_openstep_literal_and_escaped_keys_are_rejected_before_plutil(self):
        for raw in (b'"same"="one";"same"="two";', b'"k"="one";"\\U006b"="two";'):
            path = self.resource('Frameworks/Unit.framework/en.lproj/Duplicate.strings', raw)
            with patch.object(strict.subprocess, 'run') as called, self.assertRaises(strict.DuplicateKeyError):
                scan.table(path)
            called.assert_not_called()

    def test_malformed_xml_never_succeeds_via_lossy_fallback(self):
        path = self.resource('Frameworks/Unit.framework/en.lproj/Broken.strings', b'<?xml version="1.0"?><plist><dict>')
        with patch.object(strict.subprocess, 'run') as called, self.assertRaises(ValueError):
            scan.table(path)
        called.assert_not_called()

    def test_locale_container_metadata_is_not_a_translation(self):
        value = {language: {'key': text} for language, text in ANCHORS.items()}
        value['_comment'] = {'key': 'SYNTHETIC metadata'}
        value['English'] = {'key': 'SYNTHETIC name is not a locale code'}
        self.resource('Frameworks/Unit.framework/Localizable.loctable', plistlib.dumps(value))
        report = scan.discover(self.root, ANCHORS)
        self.assertEqual({row['resource_locale'] for row in report['groups'][0]['actual_resource_values']}, set(ANCHORS))
        self.assertTrue(report['resource_map_uniquely_bound'])

    def test_budget_exhaustion_is_partial_not_complete(self):
        path = self.resource('Frameworks/Unit.framework/en.lproj/One.strings', plistlib.dumps({'key': 'UNIT'}))
        with patch.object(strict, 'resource_files', return_value=([path], [])), \
                patch.object(scan.time, 'monotonic', side_effect=itertools.chain([0], itertools.repeat(2))):
            report = scan.discover(self.root, ANCHORS, max_seconds=1)
        self.assertTrue(report['budget_exhausted'])
        self.assertFalse(report['resource_scan_complete'])
        self.assertFalse(report['resource_map_uniquely_bound'])

    def test_plutil_cannot_change_source_values(self):
        path = self.resource('Frameworks/Unit.framework/en.lproj/One.strings', b'"key"="actual source";')
        with patch.object(strict.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout=b'{"key":"changed"}')):
            with self.assertRaisesRegex(ValueError, 'differs'):
                scan.table(path)

    def test_bounded_resource_size_is_enforced(self):
        path = self.resource('Frameworks/Unit.framework/en.lproj/One.strings', plistlib.dumps({'key': 'UNIT'}))
        with patch.object(strict, 'MAX_BYTES', 1), self.assertRaisesRegex(ValueError, 'bounded'):
            scan.table(path)

    def test_openstep_escape_and_native_conversion_must_agree(self):
        expected = {'key': 'line\n☀'}
        path = self.resource('Frameworks/Unit.framework/en.lproj/One.strings', b'/* UNIT */ "key"="line\\n\\U2600";')
        with patch.object(strict.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout=json.dumps(expected).encode())):
            self.assertEqual(scan.table(path), expected)

    def test_partial_discovery_never_promotes_to_permission_approval(self):
        self.pair()
        report = scan.discover(self.root, ANCHORS)
        report['resource_map_uniquely_bound'] = False
        output = self.root / 'output'; output.mkdir()
        result = probe.retain_evidence(report, self.root, output)
        self.assertEqual(result['status'], 'PARTIAL_OR_UNBOUND')
        self.assertEqual(result['native_permission_route'], 'NOT RUN')
        self.assertFalse(result['capture_use_authorized'])

    def test_native_label_provenance_shape_and_negative_mutations(self):
        proof = {'schema': 1, 'source': 'actual retained native SpringBoard AX', 'bindings': [
            {'language': language, 'exact_native_label': label, 'line': 1, 'actual_ax_sha256': 'a' * 64,
             'source_commit': 'b' * 40, 'source_run': '1', 'source_attempt': '1',
             'actual_ax_line': "Button, SYNTHETIC UNIT ONLY, label: '" + label + "'"}
            for language, label in ANCHORS.items()]}
        self.assertTrue(probe.validate_label_provenance(ANCHORS, proof))
        for field, bad in (('exact_native_label', 'WRONG'), ('line', True), ('line', 0),
                           ('actual_ax_sha256', 'x'), ('source_attempt', '01'),
                           ('actual_ax_line', "Other, label: 'AR-SYNTHETIC-ONLY'")):
            changed = deepcopy(proof); changed['bindings'][0][field] = bad
            with self.subTest(field=field), self.assertRaises((ValueError, TypeError)):
                probe.validate_label_provenance(ANCHORS, changed)
        changed = deepcopy(proof); changed['bindings'] = [proof['bindings'][0]] * 2
        with self.assertRaises(ValueError):
            probe.validate_label_provenance(ANCHORS, changed)

    def test_multiple_xml_root_values_are_not_collapsed(self):
        for language, text in ANCHORS.items():
            raw = ('<plist><dict><key>hidden.key</key><string>' + text +
                   '</string></dict><dict><key>last.key</key><string>' + text + '</string></dict></plist>').encode()
            self.resource('Frameworks/Unit.framework/' + language + '.lproj/Localizable.strings', raw)
        report = scan.discover(self.root, ANCHORS)
        self.assertEqual(len(report['parse_errors']), 2)
        self.assertFalse(report['resource_scan_complete'])
        self.assertFalse(report['resource_map_uniquely_bound'])

    def test_nonfinite_json_constants_prevent_completeness(self):
        self.pair()
        for constant in (b'NaN', b'Infinity', b'-Infinity'):
            self.resource('Frameworks/Bad.framework/Bad.loctable', b'{"bad":' + constant + b'}')
            report = scan.discover(self.root, ANCHORS)
            self.assertEqual(report['status'], 'RESOURCE_GROUP_PARTIAL')
            self.assertFalse(report['resource_scan_complete'])
            self.assertFalse(report['resource_map_uniquely_bound'])

    def test_directory_classification_error_before_suffix_filter_is_recorded(self):
        self.pair()
        hidden = self.root / 'System/Library/PrivateFrameworks/Hidden.framework'
        hidden.mkdir(parents=True)
        real = Path.lstat
        def blocked(path, *args, **kwargs):
            if path == hidden:
                raise PermissionError(13, 'SYNTHETIC directory classification', str(hidden))
            return real(path, *args, **kwargs)
        with patch.object(Path, 'lstat', blocked):
            report = scan.discover(self.root, ANCHORS)
        self.assertFalse(report['resource_map_uniquely_bound'])
        self.assertTrue(any(row['resource'].endswith('Hidden.framework') for row in report['traversal_errors']))

    def test_parsed_value_and_hash_share_one_immutable_read(self):
        self.pair()
        path = self.root / 'System/Library/Frameworks/Unit.framework/ar.lproj/Localizable.strings'
        original = path.read_bytes()
        real = Path.read_bytes
        visits = [0]
        def mutate_after_read(source):
            raw = real(source)
            if source == path and visits[0] == 0:
                visits[0] += 1
                source.write_bytes(plistlib.dumps({'exact.key': 'SYNTHETIC CHANGED'}))
            return raw
        with patch.object(Path, 'read_bytes', mutate_after_read):
            report = scan.discover(self.root, ANCHORS)
        anchor = report['groups'][0]['anchor_bindings']['ar'][0]
        self.assertEqual(anchor['resource_sha256'], __import__('hashlib').sha256(original).hexdigest())
        self.assertFalse(report['resource_map_uniquely_bound'])
        self.assertEqual(report['parse_errors'][0]['phase'], 'candidate-values')

    def test_last_candidate_parse_overrun_is_not_complete(self):
        self.pair()
        real = scan.snapshot
        visits, now = {}, [0]
        def slow(path):
            answer = real(path)
            visits[path] = visits.get(path, 0) + 1
            if 'ja.lproj' in str(path) and visits[path] == 2:
                now[0] = 2
            return answer
        with patch.object(scan, 'snapshot', side_effect=slow), patch.object(scan.time, 'monotonic', side_effect=lambda: now[0]):
            report = scan.discover(self.root, ANCHORS, max_seconds=1)
        self.assertTrue(report['budget_exhausted'])
        self.assertFalse(report['resource_map_uniquely_bound'])
        self.assertTrue(any(row['phase'] == 'candidate-values-finished' for row in report['parse_errors']))

    def test_deep_malformed_json_is_a_retained_parse_error(self):
        self.pair()
        self.resource('Frameworks/Bad.framework/Bad.loctable', b'[' * 2000 + b'!')
        report = scan.discover(self.root, ANCHORS)
        self.assertEqual(report['status'], 'RESOURCE_GROUP_PARTIAL')
        self.assertFalse(report['resource_map_uniquely_bound'])
        self.assertEqual(report['parse_errors'][0]['error_type'], 'RecursionError')

    def test_last_retention_copy_overrun_is_partial_with_bytes_reported(self):
        self.pair()
        report = scan.discover(self.root, ANCHORS)
        output = self.root / 'retained'
        real, now = scan.sha, [0]
        def slow(path):
            answer = real(path)
            if path.is_relative_to(output) and 'ja.lproj' in str(path):
                now[0] = 2
            return answer
        with patch.object(scan, 'sha', side_effect=slow), patch.object(scan.time, 'monotonic', side_effect=lambda: now[0]):
            result = scan.retain_resources(report, self.root, output, max_seconds=1)
        manifest = json.loads((output / 'manifest.json').read_text())
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(manifest['unavailable'][0]['error_type'], 'TimeoutError')
        self.assertTrue(manifest['unavailable'][0]['bytes_retained'])
        self.assertFalse(manifest['unavailable'][0]['verified'])

    def test_interrupted_write_reports_actual_partial_bytes(self):
        self.pair()
        report = scan.discover(self.root, ANCHORS)
        output = self.root / 'retained'
        real = Path.open
        class Interrupted:
            def __init__(self, stream): self.stream = stream
            def __enter__(self): self.stream.__enter__(); return self
            def __exit__(self, *args): return self.stream.__exit__(*args)
            def write(self, raw):
                self.stream.write(raw[:8]); self.stream.flush()
                raise OSError('SYNTHETIC interrupted copy')
        def opened(path, mode='r', *args, **kwargs):
            stream = real(path, mode, *args, **kwargs)
            return Interrupted(stream) if mode == 'xb' and path.is_relative_to(output) else stream
        with patch.object(Path, 'open', opened):
            result = scan.retain_resources(report, self.root, output)
        manifest = json.loads((output / 'manifest.json').read_text())
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['file_count'], 0)
        for row in manifest['unavailable']:
            self.assertTrue(row['bytes_retained'])
            self.assertEqual(row['retained_bytes'], 8)
            self.assertEqual(row['retained_sha256'], scan.sha(output / row['resource']))
            self.assertFalse(row['verified'])

    def rejected_resource_retained(self, raw):
        self.pair()
        path = self.resource('PrivateFrameworks/Bad.framework/Bad.loctable', raw)
        report = scan.discover(self.root, ANCHORS)
        self.assertFalse(report['resource_scan_complete'])
        self.assertFalse(report['resource_map_uniquely_bound'])
        self.assertEqual(report['parsed_resource_files'], 2)
        self.assertEqual(len(report['parse_errors']), 1)
        output = self.root / 'diagnostic-output'
        output.mkdir()
        result = probe.retain_evidence(report, self.root, output)
        self.assertEqual(result['status'], 'PARTIAL_OR_UNBOUND')
        retained = output / 'actual-resources' / path.relative_to(self.root)
        self.assertEqual(retained.read_bytes(), raw)
        self.assertEqual(scan.sha(retained), scan.sha(path))

    def test_nonstring_binary_key_does_not_hide_a_subtree(self):
        raw = plistlib.dumps({'X': {locale: {'second.key': value} for locale, value in ANCHORS.items()}}, fmt=plistlib.FMT_BINARY)
        self.assertEqual(raw.count(b'\x51X'), 1)
        raw = raw.replace(b'\x51X', b'\x10X', 1)
        with self.assertRaises(ValueError):
            strict.decode(raw)
        self.rejected_resource_retained(raw)

    def test_malformed_plist_date_is_retained_as_parse_failure(self):
        raw = b'<plist version="1.0"><dict><key>bad.date</key><date>not-a-date</date></dict></plist>'
        with self.assertRaises(ValueError):
            strict.decode(raw)
        self.rejected_resource_retained(raw)

    def test_plutil_receives_exact_immutable_stdin_bytes(self):
        raw = b'"key"="UNIT";'
        path = self.resource('Frameworks/Unit.framework/en.lproj/One.strings', raw)
        with patch.object(strict.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout=b'{"key":"UNIT"}')) as called:
            scan.table(path)
        self.assertEqual(called.call_args.kwargs['input'], raw)
        self.assertEqual(called.call_args.args[0][-2:], ['--', '-'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
