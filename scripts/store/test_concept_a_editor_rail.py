"""Offline editor contracts. Analytical AX/unit receipts NEVER approve native UI.

Positive consumer controls live only in a disposable UNIT_ONLY folder. Their
PNGs are untouched historical bytes, not a purported corrected native capture.
No sidecar is ever written into retained real artifact or export directories.
"""
from copy import deepcopy
import inspect
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from PIL import Image

import audit_concept_a_localized_1320 as independent
import concept_a_editor_rail as rail
import concept_a_locales as locales

ROOT = Path(os.environ.get('GALERIQ_CONCEPT_A_EVIDENCE_ROOT', 'F:/HermesOutput/GaleriQ/ConceptA-3b-50'))
NATIVE = ROOT / 'run-47417724046/attempt-1/native-artifact/de'


def translated(tree, delta):
    """Analytical AX mutation only, never corrected image or native evidence."""
    lines = tree.splitlines(); active = False
    for i, line in enumerate(lines):
        if "identifier: 'editor.tools'" in line: active = True; continue
        if active and re.search(r'^\s*(?:Other|Button|Image|StaticText),', line):
            match = rail.FRAME.search(line)
            if match:
                x, y, w, h = map(float, match.groups())
                lines[i] = line[:match.start()] + '{{' + f'{x + delta:.4f}, {y:.4f}' + '}, {' + f'{w:.4f}, {h:.4f}' + '}}' + line[match.end():]
    return '\n'.join(lines)


def restore_legacy_editor_scope(source):
    """Normalize ONLY this tested additive helper + guarded capture call."""
    guarded = ('        if isConceptALocalized {\n'
               '            try captureConceptALocalizedEditorRail(assetID: conceptAID("CA_30_pretty_08.jpg", in: initial))\n'
               '        } else {\n            snap("concept-a-editor")\n        }')
    if source.count(guarded) != 1: raise ValueError('Exact localized editor guard/call missing')
    source = source.replace(guarded, '        snap("concept-a-editor")')
    source, count = re.subn(r'^    /// Localized marketing capture only:.*?^    }\n\n', '', source, flags=re.M | re.S)
    if count != 1: raise ValueError('One separately gated editor helper required')
    return source


class EditorRailContracts(unittest.TestCase):
    def setUp(self):
        self.tree = (NATIVE / 'screenshots/concept-a-editor.txt').read_text(encoding='utf-8')
        self.geometry = rail.parse(self.tree)

    def test_real_retained_geometry_rejects_clipped_label_and_keeps_native_bytes(self):
        self.assertEqual(rail.sha(NATIVE / 'screenshots/concept-a-editor.png'),
                         '6d16599f7e6c1e77c00dc3cc148d13d12cd7cd64f712a8cdc1e9ae41737bd3aa')
        self.assertEqual(rail.sha(NATIVE / 'screenshots/concept-a-editor.txt'),
                         'adbd8da0d7abb45c4e266b184c90a57f7b1668c66f54032167c046ef3d496ea7')
        self.assertFalse(rail.fits(self.geometry))
        self.assertEqual(self.geometry['controls'][3]['label'], 'Retusche')
        self.assertEqual(len(self.geometry['controls']), 7)
        self.assertAlmostEqual(rail.target_delta(self.geometry), -145.5)

    def test_analytical_translation_is_not_a_native_capture(self):
        for delta, fits in [(-145.5, True), (-28.35, True), (-50, False), (-260, False)]:
            with self.subTest(delta=delta):
                self.assertIs(rail.fits(rail.parse(translated(self.tree, delta))), fits)
        # All current smoke trees exercise the real wire, including RTL ordering.
        for lang in ('ar', 'de', 'ja'):
            tree = (NATIVE.parent / lang / 'screenshots/concept-a-editor.txt').read_text(encoding='utf-8')
            g = rail.parse(tree)
            delta = rail.target_delta(g)
            self.assertTrue(rail.fits(g, delta))
            moved = rail.parse(translated(tree, delta))
            self.assertTrue(rail.fits(moved))
            if lang == 'ar':
                self.assertAlmostEqual(delta, 25.55)
                # Prior -58.5 widest-band selection was an unreachable RTL bounce.
                with self.assertRaisesRegex(ValueError, 'overscrolled'):
                    rail.parse(translated(tree, -58.5))

    def test_missing_duplicate_identifier_only_and_invalid_geometry_rejected(self):
        line = next(l for l in self.tree.splitlines() if "identifier: 'editor.tool.filter'" in l)
        for tree in [self.tree.replace(line, ''), self.tree.replace(line, line + '\n' + line),
                     self.tree.replace("label: 'Filter'", "identifier: 'UNIT_ONLY_Filter'"),
                     self.tree.replace('{75.7, 44.0}', '{0.0, 44.0}'),
                     self.tree.replace('{255.0, 788.0}', '{nan, 788.0}')]:
            with self.subTest(tree=tree[-200:]), self.assertRaises(ValueError): rail.parse(tree)
        for bad in (True, float('nan'), float('inf')):
            with self.subTest(delta=bad), self.assertRaises(ValueError): rail.fits(self.geometry, bad)

    def test_source_guard_and_legacy_preservation_scope(self):
        swift = (locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
        helper = swift.split('private func captureConceptALocalizedEditorRail(', 1)[1].split('private func captureConceptACreativeTools(', 1)[0]
        for required in ['conceptAV4Require(isConceptALocalized', 'for index in 0..<4', 'for index in 0..<6',
                         'let text = leaves.element', 'thenHoldForDuration: 0.5', '"editorBefore": beforeEditor',
                         '"previousFile":', 'conceptAV4EditorReady("l10n-editor-rail-before"',
                         'conceptAV4EditorReady("l10n-editor-rail-after"']:
            self.assertIn(required, helper)
        for forbidden in ['app.swipe', '.environment(', 'model.recipe =', 'language ==', 'Thread.sleep']:
            self.assertNotIn(forbidden, helper)
        baseline = subprocess.check_output(['git', 'show',
            '4aac56bf82a48e81af0674868887b2d63f8948a4:PhotoMaidUITests/AppStoreCaptureTests.swift'], cwd=locales.ROOT).decode().replace('\r\n', '\n')
        self.assertEqual(restore_legacy_editor_scope(swift), baseline)
        self.assertIn('let axData = try Data(contentsOf:', helper)
        self.assertIn('rail.viewport.maxX - rail.content.maxX', helper)
        self.assertIn('rail.viewport.minX - rail.content.minX', helper)
        self.assertNotIn('import concept_a_editor_rail', inspect.getsource(independent))
        self.assertIn('independent_editor_rail(root, target, p)', inspect.getsource(independent.native_records))

    def test_old_real_source_cannot_pass_new_receipt_gate(self):
        with self.assertRaises((FileNotFoundError, ValueError)):
            rail.audit(NATIVE, locales.resolve('de-DE'), json.loads((NATIVE / 'concept-a-evidence.json').read_bytes()))

    def unit_package(self, root, language='de'):
        root.mkdir(exist_ok=True)
        (root / 'screenshots').mkdir(); (root / 'stills').mkdir()
        native = NATIVE.parent / language
        tree = (native / 'screenshots/concept-a-editor.txt').read_text(encoding='utf-8')
        final_tree = translated(tree, rail.target_delta(rail.parse(tree)))
        png = (native / 'screenshots/concept-a-editor.png').read_bytes()
        source, ax = 'screenshots/concept-a-editor.png', 'screenshots/concept-a-editor.txt'
        (root / source).write_bytes(png); (root / ax).write_text(final_tree, encoding='utf-8')
        def sample(prefix, tree, time):
            file, axfile, previous = f'stills/{prefix}-1.png', f'stills/{prefix}-1.txt', f'stills/{prefix}-0.png'
            for p in (file, previous): (root / p).write_bytes(png)
            (root / axfile).write_text(tree, encoding='utf-8')
            return {'file': file, 'sha256': rail.sha(root / file), 'axFile': axfile, 'axSHA256': rail.sha(root / axfile),
                    'previousFile': previous, 'geometry': rail.parse(tree), 'captureStarted': time, 'captureFinished': time + .1}
        before = sample('editor-rail-before', tree, 1)
        moved = sample('editor-rail-drag-0', final_tree, 3)
        final = sample('editor-rail-final', final_tree, 5)
        old = json.loads((native / 'concept-a-evidence.json').read_bytes())
        actual = next(r['state']['editorV4'] for r in old if r['checkpoint'] == 'editor-original-selected')
        observations = [{'checkpoint': 'l10n-initial-library', 'state': {'inventory': deepcopy(old[0]['state']['inventory'])}},
                        {'checkpoint': 'editor-original-selected', 'state': {'selection': deepcopy(next(
                            r['state']['selection'] for r in old if r['checkpoint'] == 'editor-original-selected'))}}]
        observations += [{'checkpoint': cp, 'state': {'editorV4': deepcopy(actual)}} for cp in
                        ('l10n-editor-rail-before', 'l10n-editor-rail-after')]
        core = {k: actual[k] for k in rail.CORE}
        row = locales.resolve('ar-SA' if language == 'ar' else 'de-DE')
        r = {'schema': 1, 'status': 'PASS', 'method': rail.METHOD, 'visualApproval': 'NOT RUN',
             'language': language, 'storeLocale': row['store_locale'], 'appleLocale': row['apple_locale'],
             'source': source, 'sourceSHA256': rail.sha(root / source), 'sourceAX': ax, 'sourceAXSHA256': rail.sha(root / ax),
             'before': before, 'final': final, 'editorBefore': core, 'editorAfter': deepcopy(core),
             'beforeCheckpoint': 'l10n-editor-rail-before', 'afterCheckpoint': 'l10n-editor-rail-after',
             'attempts': [{'index': 0, 'beforeGeometry': before['geometry'], 'requestedDelta': rail.target_delta(before['geometry']),
                           'started': 2, 'finished': 4, 'after': moved}]}
        def save():
            (root / 'localized-editor-rail.json').write_text(json.dumps(r), encoding='utf-8')
            (root / 'concept-a-evidence.json').write_text(json.dumps(observations), encoding='utf-8')
            return {'locale': row, 'gates': {
                'editor_rail': {'receipt_sha256': rail.sha(root / 'localized-editor-rail.json')},
                'actual_photokit': {'native_observation_sha256': rail.sha(root / 'concept-a-evidence.json')}}}
        return r, observations, save

    def test_precise_native_rectangles_and_rounded_ax_have_compatible_delta(self):
        scratch = ROOT / 'scratch'; scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='UNIT_ONLY-editor-precision-', dir=scratch) as tmp:
            root = Path(tmp); r, log, save = self.unit_package(root, 'ar')
            g = r['before']['geometry']
            # Model full-precision 1/3-pt native rectangles behind the saved
            # one-decimal AX wire. This is analytical, not recaptured evidence.
            for rect in [g['content'], *[a[k] for a in g['controls'] for k in ('buttonFrame', 'textFrame')]]:
                for key in ('x', 'width'): rect[key] = round(rect[key] * 3) / 3
            r['attempts'][0]['beforeGeometry'] = deepcopy(g)
            rounded = rail.parse((root / r['before']['axFile']).read_text(encoding='utf-8'))
            delta = r['attempts'][0]['requestedDelta'] = rail.target_delta(g)
            self.assertGreater(abs(delta - rail.target_delta(rounded)), .001)
            p = save(); target = locales.resolve('ar-SA')
            self.assertEqual(rail.audit(root, target, log)['status'], 'PASS')
            self.assertEqual(independent.independent_editor_rail(root, target, p)['status'], 'PASS')
            # Preserve the exact delta assertion, not a wider tolerance.
            r['attempts'][0]['requestedDelta'] = rail.target_delta(rounded)
            p = save()
            for consumer in (lambda: rail.audit(root, target, log), lambda: independent.independent_editor_rail(root, target, p)):
                with self.assertRaisesRegex(ValueError, 'band'): consumer()

    def test_real_adapter_shapes_and_independent_negative_controls_unit_only(self):
        scratch = ROOT / 'scratch'; scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='UNIT_ONLY-editor-contract-', dir=scratch) as tmp:
            root = Path(tmp); r, log, save = self.unit_package(root)
            p = save()
            self.assertEqual(rail.audit(root, locales.resolve('de-DE'), log)['status'], 'PASS')
            self.assertEqual(independent.independent_editor_rail(root, locales.resolve('de-DE'), p)['status'], 'PASS')
            original_r, original_log = deepcopy(r), deepcopy(log)
            for mutation in ('clipped-source', 'changed-source-bytes', 'changed-photo-pixel', 'wrong-asset',
                             'same-wrong-asset-both', 'wrong-selection', 'missing-inventory',
                             'same-frame-as-pair', 'missing-attempts', 'five-attempts', 'no-drag', 'wrong-delta', 'backward-time',
                             'wrong-publication', 'stale-observation', 'false-visual-pass', 'missing-receipt'):
                r.clear(); r.update(deepcopy(original_r)); log[:] = deepcopy(original_log)
                (root / r['sourceAX']).write_text(translated(self.tree, -145.5), encoding='utf-8')
                (root / r['source']).write_bytes((NATIVE / 'screenshots/concept-a-editor.png').read_bytes())
                if mutation == 'clipped-source':
                    (root / r['sourceAX']).write_text(self.tree, encoding='utf-8'); r['sourceAXSHA256'] = rail.sha(root / r['sourceAX'])
                elif mutation == 'changed-source-bytes':
                    with (root / r['source']).open('ab') as stream: stream.write(b'UNIT_ONLY')
                elif mutation == 'changed-photo-pixel':
                    image = Image.open(root / r['source']).convert('RGB'); image.putpixel((100, 500), (1, 2, 3)); image.save(root / r['source'])
                    # Rebind source and stable pair so the protected photo comparison is exercised.
                    data = (root / r['source']).read_bytes()
                    for file in (r['final']['file'], r['final']['previousFile']): (root / file).write_bytes(data)
                    r['sourceSHA256'] = r['final']['sha256'] = rail.sha(root / r['source'])
                elif mutation in ('wrong-asset', 'wrong-publication'):
                    key = 'assetID' if mutation == 'wrong-asset' else 'publishedPreviewPixelSHA256'
                    log[-1]['state']['editorV4'][key] = 'CHANGED_UNIT_ONLY'; r['editorAfter'][key] = 'CHANGED_UNIT_ONLY'
                elif mutation == 'same-wrong-asset-both':
                    for row in log[2:]: row['state']['editorV4']['assetID'] = 'OTHER_UNIT_ONLY'
                    for key in ('editorBefore', 'editorAfter'): r[key]['assetID'] = 'OTHER_UNIT_ONLY'
                elif mutation == 'wrong-selection': log[1]['state']['selection']['sourceFiles'] = ['CA_30_pretty_01.jpg']
                elif mutation == 'missing-inventory': log.pop(0)
                elif mutation == 'same-frame-as-pair': r['final']['previousFile'] = r['final']['file']
                elif mutation == 'missing-attempts': r.pop('attempts')
                elif mutation == 'five-attempts': r['attempts'] *= 5
                elif mutation == 'no-drag': r['attempts'] = []
                elif mutation == 'wrong-delta': r['attempts'][0]['requestedDelta'] = -58.5
                elif mutation == 'backward-time': r['attempts'][0]['finished'] = 2
                elif mutation == 'stale-observation': log.pop()
                elif mutation == 'false-visual-pass': r['visualApproval'] = 'PASS'
                p = save()
                if mutation == 'missing-receipt': (root / 'localized-editor-rail.json').unlink()
                for consumer in (lambda: rail.audit(root, locales.resolve('de-DE'), log),
                                 lambda: independent.independent_editor_rail(root, locales.resolve('de-DE'), p)):
                    with self.subTest(mutation=mutation), self.assertRaises((ValueError, FileNotFoundError)):
                        consumer()
                # Restore every file modified by this mutation before the next probe.
                for file in (original_r['final']['file'], original_r['final']['previousFile']):
                    (root / file).write_bytes((NATIVE / 'screenshots/concept-a-editor.png').read_bytes())


if __name__ == '__main__':
    unittest.main()
