#!/usr/bin/env python3
"""Smoke-2 offline contracts: labels/AX parsing and shell flags, NOT native PASS.

GALERIQ_SMOKE2_EVIDENCE adds read-only checks against 47108016064/1.
Mutation cases below are labelled structural controls, never capture evidence.
"""
import copy
import hashlib
import inspect
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import collect_concept_a_l10n_provenance as collector
import concept_a_locales as locales

EVIDENCE = os.environ.get('GALERIQ_SMOKE2_EVIDENCE')
SWIFT = (locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
SHELL = (locales.ROOT / 'scripts/store/capture.sh').read_text(encoding='utf-8')
METHOD = 'one native dialog debugDescription; no live descendant-index enumeration'


def labelled_tree(title='Allow “GaleriQ” to delete 5 photos?', role='Alert', buttons=('Don’t Allow', 'Delete')):
    # Labelled structural AX control, not purported native output.
    return (f"Attributes: {role}, synthetic-control, {{{{0, 0}}, {{320, 438}}}}, label: '{title}'\n"
            'Element subtree:\n'
            "  StaticText, synthetic-control, label: 'Recently Deleted for 30 days'\n" +
            ''.join(f"  Button, synthetic-control, label: '{label}'\n" for label in buttons))


class OfflineDialogContracts(unittest.TestCase):
    def test_similar_scene_cannot_accept_blurry_fallback(self):
        control = {'schema': 1, 'status': 'PASS', 'kind': 'similar',
                   'source': 'screenshots/concept-a-v4-smart-review.png',
                   'noSyntheticResults': True, 'resultsButton': 'labelled structural control'}
        collector.validate_similar_scene(control)  # Shape only; no native scene certified.
        for key, value in [('kind', 'blurry'), ('kind', 'series'), ('resultsButton', ''),
                           ('noSyntheticResults', False), ('status', 'FAIL')]:
            changed = {**control, key: value}
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                collector.validate_similar_scene(changed)
        body = SWIFT.split('private func captureConceptALocalizedSmartReview()', 1)[1].split('    /// Read a single coherent', 1)[0]
        self.assertIn('launch("similar")', body)
        self.assertIn('let results = e("analysis.swipe")', body)
        self.assertNotIn('launch("blurry")', body)
        test09 = SWIFT.split('func test09ConceptALocalizedStoreScreenshots()', 1)[1].split('    private func conceptALocalizedHasKnownNotification', 1)[0]
        self.assertIn('try captureConceptALocalizedSmartReview()', test09)
        self.assertNotIn('try captureConceptAV4SmartReview()', test09)
        self.assertNotIn('"ana_blurry"', test09)
        self.assertIn("item.get('key') == 'ana_similar'", inspect.getsource(collector.validate_ui))

    def test_known_notification_ocr_and_preflight_are_outside_the_burst(self):
        for text in ('Apple Intelligenceの準備ができました', 'APPLE\nINTELLIGENCE',
                     'Apple Intelligence ist bereit'):
            self.assertTrue(collector.known_notification_present(text))
        self.assertFalse(collector.known_notification_present('In 2 Tagen wieder\nÄndern'))
        with self.assertRaises(ValueError):
            collector.known_notification_present(None)
        loop = SWIFT.split('var nativeFrames: [(shot:', 1)[1].split('let acquisitionFinished', 1)[0]
        for forbidden in ('VNRecognizeTextRequest', 'debugDescription', 'pngRepresentation',
                          'conceptALocalizedAwaitNoSystemBanner', 'conceptALocalizedHasKnownNotification'):
            self.assertNotIn(forbidden, loop)
        gate = SWIFT.split('frames[index]["expectedDate"]', 1)[1].split('frames[index]["actualDateAndChangeVisible"]', 1)[0]
        self.assertIn('conceptALocalizedHasKnownNotification(actualText)', gate)
        self.assertIn('visible = visible && !notification', gate)
        self.assertIn('not known_notification_present(selected[\'recognizedText\'])', inspect.getsource(collector.validate_states))
        source = SWIFT.split('func test09ConceptALocalizedStoreScreenshots()', 1)[1]
        self.assertLess(source.index('try conceptALocalizedAwaitNoSystemBanner("localized-before-held-swipe")'), source.index('let heldAt ='))
        self.assertLess(source.index('try conceptALocalizedAwaitNoSystemBanner("localized-before-later-swipe")'), source.index('let laterHeldAt ='))

    def test_notification_preflight_rejects_false_count_timing_or_contaminated_tree(self):
        # Labelled text-only structural control. Never a purported native capture.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'labelled-control.txt'
            path.write_text('STRUCTURAL CONTROL: no native source or visual approval', encoding='utf-8')
            proof = {'schema': 1, 'method': 'native SpringBoard notification preflight outside acquisition loop',
                     'initiallyPresent': False, 'remainingBannerCount': 0, 'waitStarted': 1, 'verifiedAt': 2,
                     'systemAXFile': 'labelled-control.txt', 'systemAXSHA256': collector.digest(path),
                     'independentSourceVisualQA': 'NOT RUN'}
            receipt = root / 'labelled-control.json'
            receipt.write_text(json.dumps(proof), encoding='utf-8')
            collector.validate_notification_preflight(root, 'labelled-control', 3)
            for key, value in [('remainingBannerCount', 1), ('remainingBannerCount', False),
                               ('verifiedAt', 3), ('systemAXSHA256', '0' * 64),
                               ('independentSourceVisualQA', 'PASS')]:
                receipt.write_text(json.dumps({**proof, key: value}), encoding='utf-8')
                with self.subTest(key=key), self.assertRaises(ValueError):
                    collector.validate_notification_preflight(root, 'labelled-control', 3)
            for dirty in ('NotificationShortLookView', 'Apple Intelligenceの準備ができました'):
                path.write_text(dirty, encoding='utf-8')
                receipt.write_text(json.dumps({**proof, 'systemAXSHA256': collector.digest(path)}), encoding='utf-8')
                with self.assertRaises(ValueError):
                    collector.validate_notification_preflight(root, 'labelled-control', 3)

    def test_labelled_alert_and_sheet_controls(self):
        for role in ('Alert', 'Sheet'):
            actual = collector.parse_native_dialog(labelled_tree(role=role), 5)
            self.assertEqual(actual['rootRole'], role)
            self.assertEqual(actual['titleNumbers'], [5])
            self.assertEqual(actual['buttonLabels'], ['Don’t Allow', 'Delete'])

    def test_wrong_app_count_and_ambiguous_buttons_rejected(self):
        for text in (labelled_tree(title='Allow OtherApp to delete 5 photos?'),
                     labelled_tree(title='Allow GaleriQ to delete 2 photos?'),
                     labelled_tree(title='Allow GaleriQ to delete photos?'),
                     labelled_tree(title='Allow GaleriQ 2 to delete 5 photos?'),
                     labelled_tree(buttons=('Delete',)),
                     labelled_tree(buttons=('Delete', 'Delete')),
                     labelled_tree(buttons=('A', 'B', 'Delete'))):
            with self.subTest(text=text), self.assertRaises(ValueError):
                collector.parse_native_dialog(text, 5)
        with self.assertRaises(ValueError):
            collector.parse_native_dialog(labelled_tree(), True)

    def test_body_30_days_or_frame_numbers_cannot_supply_title_count(self):
        with self.assertRaises(ValueError):
            collector.parse_native_dialog(labelled_tree(title='GaleriQ requests removal'), 5)

    def test_real_unicode_numerals_and_only_root_before_path(self):
        control = labelled_tree(title='Allow “GaleriQ” to delete ٥ photos?')
        control += "Path to element:\n Button, path-control, label: 'not a dialog button'\n"
        self.assertEqual(collector.parse_native_dialog(control, 5)['titleNumbers'], [5])

    def test_receipt_hash_fields_and_root_role_enforced(self):
        tree = labelled_tree()
        parsed = collector.parse_native_dialog(tree, 5)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'control.txt'
            path.write_text(tree, encoding='utf-8')
            receipt = {'schema': 1, 'count': 5, 'axFile': 'control.txt', 'method': METHOD,
                       'nativeDialogLanguageVisual': 'NOT RUN', 'axSHA256': collector.digest(path),
                       'frame': {'x': 0, 'y': 0, 'width': 320, 'height': 438}, **parsed}
            self.assertEqual(collector.validate_native_dialog(root, receipt, 5, 'control'), parsed)
            for key, value in [('axSHA256', '0' * 64), ('title', 'invented'),
                               ('rootRole', 'Other'), ('buttonLabels', ['fake', 'Delete']),
                               ('count', 2), ('nativeDialogLanguageVisual', 'PASS')]:
                changed = copy.deepcopy(receipt)
                changed[key] = value
                with self.subTest(key=key), self.assertRaises(ValueError):
                    collector.validate_native_dialog(root, changed, 5, 'control')

    def test_de_ocr_folding_is_action_only_and_not_other_languages(self):
        self.assertTrue(collector.pill_action_matches('In 2 Tagen wieder\nAndern', 'Ändern', 'de'))
        self.assertFalse(collector.pill_action_matches('In 2 Tagen wieder', 'Ändern', 'de'))
        self.assertFalse(collector.pill_action_matches('Andern', 'Ändern', 'fr'))
        self.assertFalse(collector.pill_action_matches('Andern', '', 'de'))
        source = inspect.getsource(collector.validate_states)
        self.assertIn("selected['expectedDate'].casefold() in selected['recognizedText'].casefold()", source)
        self.assertIn('isConceptALocalized && language == "de"', SWIFT)
        self.assertIn('actualText.localizedCaseInsensitiveContains(expectedDate) && changeVisible', SWIFT)
        self.assertIn('frames[index]["recognizedText"] = actualText', SWIFT)

    def test_final_system_phase_is_capture_only_with_exact_two_neutral_ids(self):
        phase = SWIFT.split('// LAST: real system PhotoKit alert.', 1)[1].split('        } catch {', 1)[0]
        native = phase.split('let nativeDialog = try conceptALocalizedSystemDialog', 1)[1]
        self.assertIn('("localized-final-system-alert", count: 2)', phase)
        self.assertIn('"nativeButtonsUntouched": true', native)
        self.assertIn('"trashAssetIDs": trashIDs.sorted()', native)
        self.assertNotIn('.tap()', native)
        self.assertNotIn('allElementsBoundByIndex', native)
        helper = SWIFT.split('private func conceptALocalizedSystemDialog(', 1)[1].split('private func conceptALocalizedAXLabel', 1)[0]
        self.assertIn('XCUIElement.ElementType.sheet.rawValue', helper)
        self.assertIn('numbers == [count]', helper)
        self.assertNotIn('allElementsBoundByIndex', helper)
        self.assertNotIn('.tap()', helper)
        vault = SWIFT.split('private func captureConceptALocalizedVault(', 1)[1].split('    /// Select ONLY this test', 1)[0]
        self.assertIn('count: 5', vault)
        self.assertIn('t("edit_mk_delete")', vault)
        self.assertIn('nativeDeleteLabel": affirmative, "nativeCancelLabel": actualOtherLabel', vault)
        self.assertEqual(vault.count('destructive.tap()'), 1)
        self.assertNotIn('shared localized delete stem', vault)

    def test_shell_syntax_and_localized_flag_scope(self):
        checked = subprocess.run(['bash', '-n'], input=SHELL, text=True, capture_output=True)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        before, branch = SHELL.split('elif [ "$CAPTURE_MODE" = concept-a-l10n ]; then', 1)
        branch, after = branch.split('\nfi\nset +e', 1)
        self.assertIn('test_locale_args=()', before)
        self.assertNotIn('-testLanguage', before)
        self.assertIn('test_locale_args=(-testLanguage "$CAPTURE_LOCALE" -testRegion "$capture_region")', branch)
        self.assertIn('"${test_locale_args[@]}" "${cases[@]}" test-without-building', after)

    def test_execute_actual_localized_shell_region_arguments_and_reject_mismatch(self):
        # Execute only the real shell argument-selection branch, no native tools.
        branch = SHELL.split('elif [ "$CAPTURE_MODE" = concept-a-l10n ]; then', 1)[1].split('\nfi\nset +e', 1)[0]
        program = ('python3() { ' + shlex.quote(sys.executable.replace('\\', '/')) + ' "$@"; }\n'
                   'test_locale_args=()\n' + branch + '\nprintf "%s\\n" "${test_locale_args[@]}"\n')
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / 'labelled-control-fixture.json'
            fixture.write_text('{}', encoding='utf-8')
            for store in ('de-DE', 'ar-SA', 'ja'):
                row = locales.resolve(store)
                env = {**os.environ, 'CAPTURE_STORE_LOCALE': store, 'CAPTURE_LOCALE': row['language'],
                       'CAPTURE_APPLE_LOCALE': row['apple_locale'], 'CAPTURE_FIXTURE_MANIFEST': fixture.as_posix(),
                       'out': Path(folder).as_posix()}
                result = subprocess.run(['bash', '-e'], input=program, text=True, capture_output=True,
                                        env=env, cwd=locales.ROOT)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), ['-testLanguage', row['language'], '-testRegion', row['region']])
                env['CAPTURE_LOCALE'] = 'en'
                rejected = subprocess.run(['bash', '-e'], input=program, text=True, capture_output=True,
                                          env=env, cwd=locales.ROOT)
                self.assertNotEqual(rejected.returncode, 0)


@unittest.skipUnless(EVIDENCE, 'No actual smoke-2 artifact supplied; native acceptance remains NOT RUN')
class RetainedFailureDiagnostics(unittest.TestCase):
    def test_actual_ja_covered_frame_is_rejected_despite_real_date_and_change(self):
        root = Path(EVIDENCE) / 'ja'
        proof = json.loads((root / 'stills/concept-a-l10n-later-swipe-after-release.json').read_text(encoding='utf-8'))
        frame = proof['frames'][proof['selectedFrameIndex']]
        self.assertIs(frame['actualDateAndChangeVisible'], True)
        self.assertIn('2日後にもう一度', frame['recognizedText'])
        self.assertIn('変更', frame['recognizedText'])
        self.assertTrue(collector.known_notification_present(frame['recognizedText']))
        path = root / f"stills/concept-a-l10n-later-swipe-after-release-frame-{frame['index']}.png"
        self.assertEqual(collector.digest(path), collector.digest(root / 'screenshots/concept-a-later.png'))

    def test_month_adapter_supplies_actual_full_image_record_not_sha_string(self):
        root = Path(EVIDENCE) / 'de'
        record = collector.v4.legacy.image_record(root / 'screenshots/concept-a-swipe.png', root)
        binding = {'file': record['file'], 'screenshotSHA256': record['sha256']}
        with self.assertRaises(TypeError):
            collector.v4.screenshot_binding(root, binding, record['file'], {record['file']: record['sha256']})
        def boundary(actual_root, records, actual_library):
            self.assertEqual(actual_root, root)
            self.assertEqual(records, {record['file']: record})
            self.assertEqual(actual_library, {})
            return collector.v4.screenshot_binding(root, binding, record['file'], records)
        # Replace only the month entrypoint to exercise its *real* screenshot
        # binding boundary. This does not invent the unreached month proof.
        with patch.object(collector.v4, 'audit_month_progress', side_effect=boundary):
            self.assertEqual(collector.audit_localized_months(root, [record], {}), record['sha256'])

    def test_real_ar_ja_native_snapshot_parses_without_index_enumeration(self):
        for language in ('ar', 'ja'):
            root = Path(EVIDENCE) / language
            native = (root / 'localized-vault-system-alert.txt').read_text(encoding='utf-8')
            parsed = collector.parse_native_dialog(native, 5)
            self.assertEqual(set(parsed['buttonLabels']), {'Delete', 'Don’t Allow'})
            with self.assertRaises(ValueError):
                collector.parse_native_dialog(native, 2)
            app_tree = (root / 'stills/localized-vault-system-alert.txt').read_text(encoding='utf-8')
            with self.assertRaises(ValueError):
                collector.parse_native_dialog(app_tree, 5)
            # Never turn parsing a failed attempt into native capture approval.
            with self.assertRaises(ValueError):
                collector.validate_test(root)

    def test_actual_de_burst_has_preserved_pixels_and_known_ocr_false_negative(self):
        root = Path(EVIDENCE) / 'de'
        proof = json.loads((root / 'stills/concept-a-l10n-later-swipe-after-release.json').read_text(encoding='utf-8'))
        self.assertIs(proof['actualDateAndChangeVisible'], False)
        self.assertIsNone(proof['selectedFrameIndex'])
        actual = [f for f in proof['frames'] if 'In 2 Tagen wieder' in f.get('recognizedText', '')]
        self.assertGreater(len(actual), 0)
        for frame in actual:
            self.assertIn('Andern', frame['recognizedText'])
            self.assertTrue(collector.pill_action_matches(frame['recognizedText'], 'Ändern', 'de'))
            self.assertTrue((root / f"stills/concept-a-l10n-later-swipe-after-release-frame-{frame['index']}.png").is_file())
        with self.assertRaises(ValueError):
            collector.validate_test(root)


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    print(json.dumps({'status': 'PASS' if result.wasSuccessful() else 'FAIL', 'tests': result.testsRun,
                      'failures': len(result.failures), 'errors': len(result.errors), 'skipped': len(result.skipped),
                      'scope': 'offline contracts and immutable failed-run diagnostics only', 'native_capture': 'NOT RUN'}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
