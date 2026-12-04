#!/usr/bin/env python3
"""Real JA trace replay and mutation controls; never native/visual approval."""
import copy
import inspect
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import collect_concept_a_l10n_provenance as collector
import concept_a_locales as locales


class HeldEventContract(unittest.TestCase):
    def traces(self):
        for variable in ('GALERIQ_3B_SMOKE03_ROOT', 'GALERIQ_3B_SMOKE04_ROOT'):
            root = Path(os.environ[variable]) / 'ja'
            yield root, collector.v4.load_evidence(root)

    def transitions(self):
        for root, rows in self.traces():
            for direction, before_name, after_name, counts in (
                ('left', 'l10n-second-trash-drag-ready', 'l10n-second-trash-drag-result', (1, 2)),
                ('right', 'l10n-second-trash-drag-result', 'l10n-keep-drag-ready', (2, 4))):
                before = collector.observed_state(rows, before_name)
                after = collector.observed_state(rows, after_name)
                self.assertEqual((before['eventCount'], after['eventCount']), counts)
                yield root, rows, direction, before, after

    def test_actual_ja_trash_and_later_have_exact_action_specific_deltas(self):
        count = 0
        for root, _, direction, before, after in self.transitions():
            with self.subTest(root=str(root), direction=direction):
                result = collector.validate_held_transition(before, after, direction)
                delta = 1 if direction == 'left' else 2
                self.assertEqual(result['expectedEventDelta'], delta)
                self.assertEqual(result['afterEvents'] - result['beforeEvents'], delta)
                self.assertEqual(result['afterIndex'], result['beforeIndex'] + 1)
                self.assertEqual(len(after['decisions']), len(before['decisions']) + 1)
                if direction == 'right':
                    new = collector.v4.decision_map(after)[result['assetID']]
                    self.assertEqual(new['revision'], 2)
                    self.assertEqual(new['dueDay'], before['twoDaysDueDay'])
                count += 1
        self.assertEqual(count, 4)

    def test_rejects_wrong_actions_events_rows_due_dates_and_successors(self):
        mutations = 0
        for root, _, direction, original_before, original_after in self.transitions():
            target = original_before['feedV4']['assetID']
            def target_row(state):
                return next(r for r in state['decisions'] if r['id'] == target)
            old_id = original_before['decisions'][0]['id']
            def old_row(state):
                return next(r for r in state['decisions'] if r['id'] == old_id)
            cases = []
            for delta in (-1, 1):
                cases.append(('event-delta-' + str(delta), lambda b, a, d=delta: a.update(eventCount=a['eventCount'] + d)))
            cases.extend([
                ('bool-event-counter', lambda b, a: a.update(eventCount=True)),
                ('existing-row-changed', lambda b, a: old_row(a).update(revision=99)),
                ('existing-bool-revision', lambda b, a: old_row(a).update(revision=True)),
                ('existing-float-revision', lambda b, a: old_row(a).update(revision=1.0)),
                ('existing-row-removed', lambda b, a: a['decisions'].remove(old_row(a))),
                ('duplicate-row', lambda b, a: a['decisions'].append(copy.deepcopy(a['decisions'][0]))),
                ('extra-new-row', lambda b, a: a['decisions'].append({'id': 'unit-only-extra', 'disposition': 'kept', 'revision': 1})),
                ('wrong-disposition', lambda b, a: target_row(a).update(disposition='kept')),
                ('wrong-revision', lambda b, a: target_row(a).update(revision=99)),
                ('bool-revision', lambda b, a: target_row(a).update(revision=True)),
                ('skipped-successor', lambda b, a: a['feedV4'].update(assetID=b['selection']['assetIDs'][-1])),
                ('unready-successor', lambda b, a: a['feedV4'].update(loadState='notReady')),
                ('selection-changed', lambda b, a: a['selection']['assetIDs'].reverse()),
                ('target-already-recorded', lambda b, a: b['decisions'].append(copy.deepcopy(target_row(a)))),
                ('missing-current', lambda b, a: b['feedV4'].pop('assetID')),
                ('wrong-direction', lambda b, a: None),
            ])
            if direction == 'right':
                cases.extend([
                    ('missing-due', lambda b, a: target_row(a).pop('dueDay')),
                    ('wrong-due', lambda b, a: target_row(a).update(dueDay='2026-12-07')),
                    ('missing-expected-due', lambda b, a: b.pop('twoDaysDueDay')),
                    ('invalid-due', lambda b, a: (b.update(twoDaysDueDay='2026-02-31'), target_row(a).update(dueDay='2026-02-31'))),
                ])
            else:
                cases.append(('trash-with-due', lambda b, a: target_row(a).update(dueDay='2026-12-06')))
            for name, mutate in cases:
                b, a = copy.deepcopy(original_before), copy.deepcopy(original_after)
                mutate(b, a)
                with self.subTest(root=str(root), direction=direction, mutation=name), self.assertRaises(ValueError):
                    collector.validate_held_transition(b, a, 'up' if name == 'wrong-direction' else direction)
                mutations += 1
        self.assertEqual(mutations, 82)

    def test_receipt_snapshot_equality_is_type_sensitive(self):
        for _, _, _, before, after in self.transitions():
            self.assertTrue(collector.same_native_json(before, copy.deepcopy(before)))
            bad = copy.deepcopy(before)
            bad['eventCount'] = float(before['eventCount'])
            self.assertFalse(collector.same_native_json(before, bad))
            bad = copy.deepcopy(after)
            bad['decisions'][0]['revision'] = float(bad['decisions'][0]['revision'])
            self.assertFalse(collector.same_native_json(after, bad))
        self.assertFalse(collector.same_native_json({'eventCount': 1}, {'eventCount': True}))

    def test_real_trace_poll_uses_the_final_sample(self):
        for _, rows in self.traces():
            samples = [r for r in rows if r['checkpoint'] == 'l10n-second-trash-drag-result']
            self.assertGreater(len(samples), 1)
            self.assertEqual(samples[0]['state']['eventCount'], 1)
            self.assertEqual(collector.observed_state(rows, 'l10n-second-trash-drag-result')['eventCount'], 2)
            damaged = copy.deepcopy(rows)
            last = [r for r in damaged if r['checkpoint'] == 'l10n-second-trash-drag-result'][-1]
            last['state']['eventCount'] = 1
            before = collector.observed_state(damaged, 'l10n-second-trash-drag-ready')
            after = collector.observed_state(damaged, 'l10n-second-trash-drag-result')
            with self.assertRaises(ValueError):
                collector.validate_held_transition(before, after, 'left')

    def test_historical_arrays_cannot_authorize_new_held_capture_receipts(self):
        for root, rows in self.traces():
            for basename, direction in (('concept-a-l10n-swipe', 'left'), ('concept-a-l10n-later-swipe', 'right')):
                with self.subTest(root=str(root), direction=direction), self.assertRaises((ValueError, FileNotFoundError)):
                    collector.validate_held_commit(root, rows, basename, direction, 'ja')

    def test_collector_uses_the_strict_helper_and_preserves_both_receipt_bindings(self):
        source = inspect.getsource(collector.validate_library)
        self.assertIn('validate_held_commit(', source)
        self.assertNotIn('before_events + 1', source)
        helper = inspect.getsource(collector.validate_held_commit)
        for token in ('validate_held_transition(', "'beforeCheckpoint'", "'afterCheckpoint'", "'afterStill'",
                      "'beforeEvents'", "'afterEvents'", "'expectedEventDelta'", 'held_ax_position('):
            self.assertIn(token, helper)

    def test_full_receipt_adapter_positive_and_binding_mutations(self):
        # UNIT-ONLY adapter metadata around unchanged historical PNG/AX bytes.
        # Renaming checkpoints/adding new observer fields cannot authorize these
        # failed-attempt sources. Canonical native evidence is never rewritten.
        checked = 0
        for root, rows in self.traces():
            before = copy.deepcopy(collector.observed_state(rows, 'l10n-second-trash-drag-result'))
            after = copy.deepcopy(collector.observed_state(rows, 'l10n-keep-drag-ready'))
            for state in (before, after):
                state['feedV4'].update(gesturePhase='idle', gestureSuspended=False)
            basename = 'unit-only-held-later'
            before_name, after_name = basename + '-before-held', basename + '-post-release'
            observations = [{'checkpoint': before_name, 'state': before}, {'checkpoint': after_name, 'state': after}]
            receipt = {'schema': 2, 'status': 'PASS', 'phase': 'post-release', 'direction': 'right',
                       'beforeCheckpoint': before_name, 'afterCheckpoint': after_name,
                       'before': copy.deepcopy(before), 'after': copy.deepcopy(after),
                       'afterStill': 'stills/' + after_name + '.png',
                       **collector.validate_held_transition(before, after, 'right')}
            with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'], prefix='galeriq-unit-held-') as tmp:
                target = Path(tmp)
                (target / 'stills').mkdir()
                for extension in ('.png', '.txt'):
                    shutil.copyfile(root / ('screenshots/concept-a-later' + extension), target / ('stills/' + after_name + extension))
                path = target / (basename + '-post-release.json')
                def check(value):
                    path.write_text(json.dumps(value), encoding='utf-8')
                    return collector.validate_held_commit(target, observations, basename, 'right', 'ja')
                self.assertEqual(check(receipt)['afterEvents'], 4)
                mutations = [
                    lambda value: value.update(schema=2.0),
                    lambda value: value.update(beforeEvents=True),
                    lambda value: value.update(afterEvents=5),
                    lambda value: value.update(beforeIndex=1),
                    lambda value: value.update(afterIndex=5),
                    lambda value: value.update(assetID=before['selection']['assetIDs'][0]),
                    lambda value: value.update(nextAssetID=after['selection']['assetIDs'][-1]),
                    lambda value: value.update(expectedEventDelta=1),
                    lambda value: value.update(beforeCheckpoint='unit-only-wrong'),
                    lambda value: value.update(afterCheckpoint='unit-only-wrong'),
                    lambda value: value.update(afterStill='screenshots/concept-a-later.png'),
                    lambda value: value['before'].update(eventCount=2.0),
                    lambda value: value['after']['decisions'][0].update(revision=float(value['after']['decisions'][0]['revision'])),
                    lambda value: value.pop('before'),
                ]
                for mutate in mutations:
                    changed = copy.deepcopy(receipt)
                    mutate(changed)
                    with self.assertRaises(ValueError):
                        check(changed)
                    checked += 1
                check(receipt)
                ax = target / ('stills/' + after_name + '.txt')
                real_ax = ax.read_text(encoding='utf-8')
                offscreen = '\n'.join(re.sub(r'\{\{[^{}]+\},\s*\{[^{}]+\}\}',
                    '{{166.7, 900.0}, {12.7, 32.7}}', line, count=1)
                    if collector.three_b.quoted(line, 'identifier') == 'feed.position' else line
                    for line in real_ax.splitlines())
                ax.write_text(offscreen, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'inside its actual viewport'):
                    check(receipt)
                ax.write_text('UNIT-ONLY: missing actual position leaf', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'feed.position'):
                    check(receipt)
        self.assertEqual(checked, 28)

    def test_actual_saved_position_rejects_offscreen_empty_missing_and_nonfinite_frames(self):
        roots, checked = 0, 0
        for root, _ in self.traces():
            name = 'screenshots/concept-a-later.png'
            self.assertEqual(collector.held_ax_position(root, name, 'ja'), (4, 5))
            real = (root / name.replace('.png', '.txt')).read_text(encoding='utf-8')
            lines = real.splitlines()
            leaf, = [line for line in lines if line.lstrip().startswith('StaticText,') and
                     collector.three_b.quoted(line, 'identifier') == 'feed.position']
            window, = [line for line in lines if line.lstrip().startswith('Window (Main),') and
                       collector.three_b.quoted(line, 'identifier') == 'store.capture.concept-a-feed']
            def change_frame(line, replacement):
                return re.sub(r'\{\{[^{}]+\},\s*\{[^{}]+\}\}', replacement, line, count=1)
            cases = [(label, real.replace(leaf, change_frame(leaf, frame))) for label, frame in (
                ('offscreen-below', '{{166.7, 900.0}, {12.7, 32.7}}'),
                ('negative-top', '{{166.7, -1.0}, {12.7, 32.7}}'),
                ('negative-left', '{{-1.0, 75.7}, {12.7, 32.7}}'),
                ('partly-right', '{{400.0, 75.7}, {12.7, 32.7}}'),
                ('partly-bottom', '{{166.7, 860.0}, {12.7, 32.7}}'),
                ('zero-width', '{{166.7, 75.7}, {0.0, 32.7}}'),
                ('zero-height', '{{166.7, 75.7}, {12.7, 0.0}}'),
                ('missing', ''),
                ('nan', '{{nan, 75.7}, {12.7, 32.7}}'),
                ('infinity', '{{166.7, 75.7}, {inf, 32.7}}'),
            )]
            cases.extend([
                ('missing-viewport', real.replace(window, '')),
                ('empty-viewport', real.replace(window, change_frame(window, '{{0.0, 0.0}, {0.0, 0.0}}'))),
                ('wrong-viewport', real.replace(window, change_frame(window, '{{0.0, 0.0}, {402.0, 900.0}}'))),
                ('duplicate-position', real.replace(leaf, leaf + '\n' + leaf)),
            ])
            for label, bad in cases:
                with self.subTest(root=str(root), mutation=label), patch.object(collector, 'local_file',
                        return_value=SimpleNamespace(read_text=lambda **kwargs: bad)), self.assertRaises(ValueError):
                    collector.held_ax_position(root, name, 'ja')
                checked += 1
            roots += 1
        self.assertEqual((roots, checked), (2, 28))

    def test_swift_contract_has_one_new_row_and_no_product_or_legacy_edits(self):
        source = (locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
        body = re.search(r'^    private func conceptALocalizedAwaitHeldCommit\b.*?^    }', source, re.M | re.S)[0]
        for token in ('direction == "right" ? 2 : 1', 'beforeEvents + expectedEventDelta',
                      'afterRows.count == beforeRows.count + 1', 'beforeIDs.contains(assetID)',
                      'Set(afterIDs) == Set(beforeIDs).union([assetID])', 'NSDictionary(dictionary:',
                      'record["revision"] as? Int == expectedEventDelta', '"expectedEventDelta": expectedEventDelta',
                      'beforeIndex == index + 1', 'afterIndex == beforeIndex + 1', '"schema": 2',
                      'position.isHittable', '!positionFrame.isEmpty', '$0.isFinite',
                      'app.windows.firstMatch.frame.contains(positionFrame)', '&& positionVisible'):
            self.assertIn(token, body)
        self.assertNotIn('thenDragTo:', body)
        self.assertNotIn('beforeEvents + 1', body)
        self.assertLess(body.index('conceptAV4Still('), body.index('try conceptAV4Require(passed'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
