#!/usr/bin/env python3
"""Retained-native replay and mutations, never native/final acceptance."""
import ast
import copy
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
import audit_concept_a_held_receipts as independent
import audit_concept_a_localized_1320 as final_audit

EVIDENCE = Path(os.environ.get('GALERIQ_CONCEPT_A_EVIDENCE_ROOT', 'F:/HermesOutput/GaleriQ/ConceptA-3b-50'))
SMOKE06 = EVIDENCE / 'run-47370845977/attempt-1/native-artifact'
SMOKE07 = EVIDENCE / 'run-47390103027/attempt-2/native-artifact'
PAIRS = (('concept-a-l10n-swipe', 'left'), ('concept-a-l10n-later-swipe', 'right'))


def provenance(root):
    return json.loads((root / 'capture_provenance.json').read_text(encoding='utf-8'))


class HeldIndependentAudit(unittest.TestCase):
    def roots(self):
        return [(SMOKE06 / language, language) for language in ('ar', 'ja')] + [
            (SMOKE07 / language, language) for language in ('de', 'ar')]

    def test_replays_eight_actual_receipts_and_bound_hashes(self):
        for root, language in self.roots():
            p = provenance(root)
            result = independent.audit(root, language, p)
            self.assertEqual(result, p['gates']['actual_photokit']['held_gesture_readbacks'])
            self.assertEqual([r['afterEvents'] - r['beforeEvents'] for r in result], [1, 2])

    def test_actual_ja_smoke03_and04_two_to_four_trace(self):
        for run in ('47313572651', '47328752685'):
            root = EVIDENCE / ('run-' + run) / 'attempt-1/native-artifact/ja'
            rows = json.loads((root / 'concept-a-evidence.json').read_text(encoding='utf-8'))
            for direction, first, last, counts in (
                ('left', 'l10n-second-trash-drag-ready', 'l10n-second-trash-drag-result', (1, 2)),
                ('right', 'l10n-second-trash-drag-result', 'l10n-keep-drag-ready', (2, 4))):
                _, before = independent.final_checkpoint(rows, first)
                _, after = independent.final_checkpoint(rows, last)
                self.assertEqual((before['eventCount'], after['eventCount']), counts)
                self.assertEqual(independent.transition(before, after, direction)['expectedEventDelta'],
                                 1 if direction == 'left' else 2)
                for wrong in (before['eventCount'], after['eventCount'] - 1,
                              after['eventCount'] + 1, True, float(after['eventCount'])):
                    bad = copy.deepcopy(after)
                    bad['eventCount'] = wrong
                    with self.assertRaisesRegex(ValueError, 'event delta'):
                        independent.transition(before, bad, direction)

    def test_action_semantics_reject_rows_dates_selection_and_successor(self):
        root = SMOKE06 / 'ja'
        for basename, direction in PAIRS:
            receipt = independent.object_file(root, basename + '-post-release.json')
            before, after = receipt['before'], receipt['after']
            target = before['feedV4']['assetID']
            def record(a):
                return next(r for r in a['decisions'] if r['id'] == target)
            cases = [lambda b, a: a['feedV4'].update(assetID=b['selection']['assetIDs'][-1]),
                     lambda b, a: a['selection']['assetIDs'].reverse(),
                     lambda b, a: record(a).update(revision=True),
                     lambda b, a: record(a).update(revision=float(record(a)['revision'])),
                     lambda b, a: record(a).update(disposition='kept'),
                     lambda b, a: a['decisions'].append(copy.deepcopy(record(a))),
                     lambda b, a: a['feedV4'].update(loadState='running')]
            if direction == 'right':
                cases += [lambda b, a: record(a).update(dueDay='2026-02-31'),
                          lambda b, a: record(a).pop('dueDay'),
                          lambda b, a: record(a).update(dueDay='2026-12-07'),
                          lambda b, a: a['decisions'][0].update(revision=99)]
            else:
                cases.append(lambda b, a: record(a).update(dueDay='2026-12-06'))
            for mutate in cases:
                b, a = copy.deepcopy(before), copy.deepcopy(after)
                mutate(b, a)
                with self.assertRaises(ValueError):
                    independent.transition(b, a, direction)

    def test_every_post_release_file_is_actually_read(self):
        root = SMOKE06 / 'ja'
        real = independent.source_file
        for basename, _ in PAIRS:
            for name in (basename + '-post-release.json', 'stills/' + basename + '-post-release.png',
                         'stills/' + basename + '-post-release.txt'):
                def deny(base, relative):
                    if relative == name:
                        raise ValueError('UNIT denied actual post-release file')
                    return real(base, relative)
                with patch.object(independent, 'source_file', side_effect=deny):
                    with self.assertRaisesRegex(ValueError, 'UNIT denied'):
                        independent.audit(root, 'ja', provenance(root))

    def test_declared_hashes_and_results_are_recomputed(self):
        root = SMOKE06 / 'ja'
        original = provenance(root)
        for i in (0, 1):
            for key in original['gates']['actual_photokit']['held_gesture_readbacks'][i]:
                bad = copy.deepcopy(original)
                bad['gates']['actual_photokit']['held_gesture_readbacks'][i][key] = 'UNIT changed'
                with self.assertRaisesRegex(ValueError, 'canonical provenance'):
                    independent.audit(root, 'ja', bad)
        bad = copy.deepcopy(original)
        bad['gates']['actual_photokit']['native_observation_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'observation hash'):
            independent.audit(root, 'ja', bad)

    def test_receipt_schema_indices_checkpoints_and_values_fail_closed(self):
        root = SMOKE06 / 'ja'
        real = independent.object_file
        basename = 'concept-a-l10n-later-swipe-post-release.json'
        for key, value in (('schema', 2.0), ('beforeEvents', True), ('expectedEventDelta', 1),
                           ('afterIndex', 5), ('beforeCheckpoint', 'UNIT wrong'),
                           ('afterStill', 'screenshots/concept-a-later.png')):
            bad = copy.deepcopy(real(root, basename))
            bad[key] = value
            def changed(base, relative):
                return bad if relative == basename else real(base, relative)
            with patch.object(independent, 'object_file', side_effect=changed):
                with self.assertRaisesRegex(ValueError, 'receipt differs|file binding changed'):
                    independent.audit(root, 'ja', provenance(root))

    def test_saved_position_requires_full_unique_finite_geometry(self):
        catalog = json.loads(independent.CATALOG.read_text(encoding='utf-8'))
        for root, language in self.roots():
            path = root / 'stills/concept-a-l10n-later-swipe-post-release.txt'
            original = path.read_text(encoding='utf-8')
            self.assertEqual(independent.position_from_saved_ax(path, language, catalog), (4, 5))
            leaf, = [s for s in original.splitlines() if s.lstrip().startswith('StaticText,') and
                     independent.attribute(s, 'identifier') == 'feed.position']
            window, = [s for s in original.splitlines() if s.lstrip().startswith('Window (Main),') and
                       independent.attribute(s, 'identifier') == 'store.capture.concept-a-feed']
            def frame(line, value):
                return re.sub(r'\{\{[^{}]+\},\s*\{[^{}]+\}\}', value, line, count=1)
            variants = [original.replace(leaf, frame(leaf, value)) for value in (
                '{{10, 900}, {20, 20}}', '{{-1, 10}, {20, 20}}', '{{10, 860}, {20, 20}}',
                '{{10, 10}, {0, 20}}', '{{nan, 10}, {20, 20}}', '{{10, 10}, {20, inf}}')]
            variants += [original.replace(leaf, ''), original.replace(leaf, leaf + '\n' + leaf),
                         original.replace(window, frame(window, '{{0, 0}, {400, 874}}'))]
            with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'], prefix='galeriq-independent-ax-') as tmp:
                temp = Path(tmp) / 'position.txt'
                for value in variants:
                    temp.write_text(value, encoding='utf-8')
                    with self.assertRaises(ValueError):
                        independent.position_from_saved_ax(temp, language, catalog)

    def test_changed_native_png_pixel_is_rejected(self):
        root = SMOKE06 / 'ja'
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'], prefix='galeriq-independent-pixel-') as tmp:
            temp = Path(tmp)
            names = ['concept-a-evidence.json']
            for basename, _ in PAIRS:
                names += [basename + '-post-release.json', 'stills/' + basename + '-post-release.png',
                          'stills/' + basename + '-post-release.txt']
            for name in names:
                (temp / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / name, temp / name)
            self.assertEqual(len(independent.audit(temp, 'ja', provenance(root))), 2)
            path = temp / 'stills/concept-a-l10n-later-swipe-post-release.png'
            with Image.open(path) as opened:
                image = opened.copy()
            pixel = image.getpixel((600, 1200))
            image.putpixel((600, 1200), ((pixel[0] + 1) % 256, *pixel[1:]))
            image.save(path)
            with self.assertRaisesRegex(ValueError, 'canonical provenance'):
                independent.audit(temp, 'ja', provenance(root))

    def test_final_checkpoint_rejects_earlier_success(self):
        root = SMOKE06 / 'ja'
        rows = json.loads((root / 'concept-a-evidence.json').read_text(encoding='utf-8'))
        name = 'concept-a-l10n-later-swipe-post-release'
        _, after = independent.final_checkpoint(rows, name)
        rows.append({'checkpoint': name, 'state': dict(after, eventCount=99)})
        before = independent.final_checkpoint(rows, 'concept-a-l10n-later-swipe-before-held')[1]
        with self.assertRaisesRegex(ValueError, 'event delta'):
            independent.transition(before, independent.final_checkpoint(rows, name)[1], 'right')

    def test_final_auditor_really_calls_independent_held_gate(self):
        for language, store in (('de', 'de-DE'), ('ar', 'ar-SA')):
            root = SMOKE07 / language
            p = provenance(root)
            alias = json.loads((root / ('store-locale-provenance/' + store + '.json')).read_text(encoding='utf-8'))
            expected = {row['file'] for row in p['screens'] + p.get('detail_screens', [])}
            # Historical sources have no new editor receipt: real production
            # consumer must now reject them, never retroactively approve them.
            with self.assertRaisesRegex(ValueError, 'Native gate not PASS: editor_rail'):
                final_audit.native_records(root, p, alias, store, expected)
            # UNIT ONLY in-memory adapter isolation, no sidecar writes or native
            # approval. Exercise the original mandatory held-audit call chain
            # without allowing the unrelated new editor gate to mask the test.
            p['gates']['editor_rail'] = {'status': 'PASS'}
            with patch.object(final_audit, 'independent_editor_rail', return_value={'UNIT_ONLY': True}) as editor:
                self.assertEqual(len(final_audit.native_records(root, p, alias, store, expected)), 13)
                editor.assert_called_once()
                with patch.object(independent, 'audit', side_effect=ValueError('UNIT mandatory held audit')) as called:
                    with self.assertRaisesRegex(ValueError, 'UNIT mandatory held audit'):
                        final_audit.native_records(root, p, alias, store, expected)
                    called.assert_called_once()

    def test_no_collector_renderer_or_shared_action_validator_import(self):
        tree = ast.parse(Path(independent.__file__).read_text(encoding='utf-8'))
        imports = [node.module or '' for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        imports += [a.name for node in ast.walk(tree) if isinstance(node, ast.Import) for a in node.names]
        self.assertFalse(any('collect_concept' in name or 'render_concept' in name for name in imports))


if __name__ == '__main__':
    unittest.main(verbosity=2)
