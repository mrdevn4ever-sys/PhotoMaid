#!/usr/bin/env python3
"""Smoke-3 regression contracts; STRUCTURAL/retained diagnosis, NOT native PASS.

GALERIQ_SMOKE3_EVIDENCE points only to immutable 47133346773/attempt-1.
Synthetic AX and non-image hash inputs below are explicitly labelled controls.
They never become a capture, canonical provenance, render approval or delivery.
"""
import copy
import inspect
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, PngImagePlugin

import collect_concept_a_l10n_provenance as collector
import concept_a_locales as locales
import run_concept_a_l10n_shard as runner

BASE = 'b36ac098a5c2474126f29cd068467dfe7684d36b'
SWIFT = (locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
EVIDENCE = os.environ.get('GALERIQ_SMOKE3_EVIDENCE')


def methods(source):
    return {match[1]: match[0] for match in re.finditer(
        r'^    (?:(?:private|override) )?func (\w+)\b.*?^    }', source, flags=re.MULTILINE | re.DOTALL)}


class SwiftScopeContracts(unittest.TestCase):
    def test_only_three_existing_localized_methods_change_and_five_helpers_are_added(self):
        old = subprocess.check_output(['git', 'show', BASE + ':PhotoMaidUITests/AppStoreCaptureTests.swift'],
                                      cwd=locales.ROOT).decode('utf-8').replace('\r\n', '\n')
        # Preserve exact legacy comparison after only the separately tested
        # normal-RTL editor predicates are expanded to ar/he/ur.
        from test_concept_a_rtl_capture_routes import validate as validate_rtl_routes
        self.assertTrue(validate_rtl_routes(SWIFT))
        self.assertEqual(old.count('language == "ar"'), 2)
        old = old.replace('language == "ar"', '["ar", "he", "ur"].contains(language)')
        from test_concept_a_editor_rail import restore_legacy_editor_scope
        before, after = methods(old), methods(restore_legacy_editor_scope(SWIFT))
        changed = {'conceptALocalizedReduceTransparency', 'captureConceptALocalizedSmartReview',
                   'test09ConceptALocalizedStoreScreenshots', 'holdSwipe'}
        self.assertGreater(len(before), 80)
        self.assertEqual(set(before) - set(after), set())
        self.assertEqual({name for name in before if before[name] != after[name]}, changed)
        for name in set(before) - changed:
            self.assertEqual(before[name], after[name], name)
        self.assertEqual(set(after) - set(before), {'conceptALocalizedMonthControls', 'conceptALocalizedOpenMonth',
            'conceptALocalizedMonthGeometry', 'captureConceptALocalizedMonths', 'captureConceptALocalizedGames',
            'captureConceptATrash3b', 'conceptALocalizedAwaitHeldCommit'})

    def test_localized_month_title_center_distinct_from_native_ellipsis(self):
        body = methods(SWIFT)['conceptALocalizedMonthControls']
        self.assertIn('button.staticTexts.matching(NSPredicate(format: "label == %@", title)).count == 1', body)
        self.assertIn('button.images.matching(identifier: "ellipsis").count == 1', body)
        self.assertIn('rows.count == 1 && menus.count == 1', body)
        self.assertNotIn('replacingOccurrences', body)
        self.assertNotIn('String(format: t("month_actions")', body)
        row = methods(SWIFT)['conceptALocalizedOpenMonth']
        self.assertIn('conceptALocalizedMonthControls(row)', row)
        self.assertIn('text.frame.midX > controls.rowButton.frame.midX', row)
        self.assertIn('return try conceptAV4Tap(text)', row)
        geometry = methods(SWIFT)['conceptALocalizedMonthGeometry']
        for required in ('conceptALocalizedMonthControls(row)', 'viewport.contains(cell.frame)',
                         'viewport.contains(menu.frame)', 'menu.isHittable', 'for attempt in 0..<8', '2263',
                         'list.exists && list.frame.contains', 'app.coordinate(withNormalizedOffset:'):
            self.assertIn(required, geometry)
        self.assertNotIn('list.isHittable', geometry)

    def test_localized_orchestration_preserves_all_strict_month_checks(self):
        all_methods = methods(SWIFT)
        legacy = all_methods['captureConceptAV4Months'].replace('captureConceptAV4Months(', 'captureConceptALocalizedMonths(')
        legacy = legacy.replace('conceptAV4OpenMonth(', 'conceptALocalizedOpenMonth(')
        legacy = legacy.replace('conceptAV4MonthGeometry(', 'conceptALocalizedMonthGeometry(')
        # Exact diagnostic/comment-only differences; no predicate or proof field is normalized.
        legacy = legacy.replace("Only test07's real five vault-original removals may precede V4",
                                'Only the real five vault-original removals may precede Months')
        legacy = legacy.replace(' // Real close: permit the production MonthsView task to recount.', '')
        legacy = legacy.replace(' // Never overwrite concept-a-months.png.', '')
        self.assertEqual(legacy, all_methods['captureConceptALocalizedMonths'])
        test = all_methods['test09ConceptALocalizedStoreScreenshots']
        self.assertIn('try captureConceptALocalizedMonths(initial: initial)', test)
        self.assertIn('try captureConceptALocalizedGames()', test)
        self.assertNotIn('try captureConceptAV4Months(', test)
        self.assertNotIn('try captureConceptAGames()', test)

    def test_settings_uses_target_language_and_observed_identifiers(self):
        body = methods(SWIFT)['conceptALocalizedReduceTransparency']
        self.assertIn('["-AppleLanguages", "(\\(language))", "-AppleLocale", appleLocale]', body)
        for identifier in ('com.apple.settings.accessibility', 'DISPLAY_AND_TEXT', 'REDUCE_TRANSPARENCY'):
            self.assertIn(identifier, body)
        self.assertIn('rows.count == 1 && rows.firstMatch.isHittable', body)
        self.assertIn('"actualNavigationIdentifiers": routeIdentifiers', body)
        self.assertNotIn('"(en)"', body)
        self.assertNotIn('label IN', body)
        self.assertIn('observedBefore == "0"', body)
        self.assertIn('if observedBefore == "1" { break }', body)

    def test_game_full_properties_bind_exact_saved_sources_and_unchanged_values(self):
        body = methods(SWIFT)['captureConceptALocalizedGames']
        self.assertLess(body.index('snap("concept-a-games")'), body.index('let actualCards ='))
        for required in ('conceptAV4AX(card)', 'card.elementType == .button', 'card.isSelected && !card.isEnabled',
                         'actualCards.compactMap { $0["value"] as? String } == values',
                         '"matchedCardAX": actualCards', '"screenshotSHA256":', '"sourceAXSHA256":'):
            self.assertIn(required, body)
        self.assertIn('validate_game_card_readback(root, game, string)', inspect.getsource(collector.validate_ui))

    def test_similar_requires_ready_start_and_actual_finished_state(self):
        body = methods(SWIFT)['captureConceptALocalizedSmartReview']
        self.assertIn('exists == true AND enabled == true AND hittable == true', body)
        self.assertIn('XCTWaiter.wait(for: [startReady], timeout: 30)', body)
        self.assertIn('if done.exists && parts.count == 2 && parts[1] > 0 && parts[0] == parts[1]', body)
        self.assertNotIn('if done.exists ||', body)
        self.assertIn('results.exists && results.isHittable', body)

    def test_runner_post_test_locale_readback_is_fail_closed_before_alias_publication(self):
        body = inspect.getsource(runner.capture)
        self.assertLess(body.index('system-locale-after-test.json'), body.index("'simctl', 'shutdown'", body.index('finally:')))
        self.assertLess(body.index('system-locale-after-test.json'), body.index("linked = folder / 'store-locale-provenance'"))
        self.assertIn("locales.primary_apple_language(after['AppleLanguages']['stdout']) != row['language']", body)
        self.assertIn("after['AppleLocale']['stdout'].strip() != row['apple_locale']", body)
        self.assertIn("any(value['exit'] != 0 for value in after.values())", body)
        self.assertIn("issues.append('post-test system locale", body)
        self.assertIn('if not issues:', body)


class GamePropertyControls(unittest.TestCase):
    """Isolated property adapter, no valid native PNG or capture provenance."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / 'screenshots').mkdir()
        self.png = self.root / 'screenshots/concept-a-games.png'
        self.ax = self.root / 'screenshots/concept-a-games.txt'
        self.png.write_bytes(b'STRUCTURAL HASH CONTROL ONLY, NOT A NATIVE PNG')
        self.prefix = 'STRUCTURAL matched'
        ids = [f'memory.card.{n}' for n in range(6)]
        self.values = [self.prefix + f', photo {n}' for n in range(6)]
        self.cards = [{'identifier': identifier, 'label': f'STRUCTURAL photo {n}', 'value': self.values[n],
            'elementType': 9, 'frame': {'x': 10, 'y': 200, 'width': 40, 'height': 60},
            'exists': True, 'enabled': False, 'selected': True, 'hittable': False}
            for n, identifier in enumerate(ids)]
        self.game = {'matchedCardIDs': ids, 'matchedValues': self.values, 'matchedPrefix': self.prefix,
            'matchedCardAX': self.cards,
            'matchedCardReadbackMethod': 'full native XCUIElement properties; saved debugDescription may truncate value',
            'screenshotSHA256': collector.digest(self.png)}
        self.write_tree()

    def tearDown(self):
        self.temp.cleanup()

    def write_tree(self, truncated=False):
        lines = ['STRUCTURAL AX CONTROL ONLY; NOT A CAPTURE']
        for card in self.cards:
            value = card['value'][:len(self.prefix) + 4] + '...' if truncated else card['value']
            lines.append("  Button, STRUCTURAL, {{10.0, 200.0}, {40.0, 60.0}}, "
                         f"identifier: '{card['identifier']}', label: '{card['label']}', value: {value}, Selected, Disabled")
        self.ax.write_text('\n'.join(lines), encoding='utf-8')
        self.game['sourceAXSHA256'] = collector.digest(self.ax)

    def test_full_and_explicitly_truncated_native_field_shapes(self):
        for truncated in (False, True):
            self.write_tree(truncated)
            result = collector.validate_game_card_readback(self.root, self.game, self.prefix)
            self.assertEqual(result['full_property_cards'], 6)
            self.assertEqual(result['visual_approval'], 'NOT RUN')

    def test_wrong_identity_value_flags_geometry_and_source_hash_are_rejected(self):
        mutations = [lambda g: g.pop('matchedCardAX'),
            lambda g: g['matchedCardAX'][0].update(value=self.prefix + ', wrong photo'),
            lambda g: g['matchedCardAX'][0].update(identifier='memory.card.23'),
            lambda g: g['matchedCardAX'][0].update(enabled=True),
            lambda g: g['matchedCardAX'][0].update(selected=False),
            lambda g: g['matchedCardAX'][0].update(label='UNOBSERVED'),
            lambda g: g['matchedCardAX'][0]['frame'].update(x=9),
            lambda g: g.update(screenshotSHA256='0' * 64),
            lambda g: g.update(sourceAXSHA256='0' * 64),
            lambda g: g['matchedCardIDs'].reverse(),
            lambda g: g['matchedCardIDs'].__setitem__(1, g['matchedCardIDs'][0])]
        for index, mutate in enumerate(mutations):
            game = copy.deepcopy(self.game)
            mutate(game)
            with self.subTest(control=index), self.assertRaises(ValueError):
                collector.validate_game_card_readback(self.root, game, self.prefix)

    def test_truncation_without_full_property_or_with_wrong_prefix_is_rejected(self):
        self.write_tree(True)
        before = self.ax.read_text(encoding='utf-8')
        after = before.replace('STRUCTURAL matched', 'STRUCTURAL other')
        self.assertNotEqual(before, after, 'The negative control must actually change the saved value prefix')
        self.ax.write_text(after, encoding='utf-8')
        self.game['sourceAXSHA256'] = collector.digest(self.ax)
        with self.assertRaises(ValueError):
            collector.validate_game_card_readback(self.root, self.game, self.prefix)
        with self.assertRaises(ValueError):
            collector.validate_game_card_readback(self.root, {k: v for k, v in self.game.items() if k != 'matchedCardAX'}, self.prefix)


class SettingsPropertyControls(unittest.TestCase):
    """Labelled synthetic text/blank-image adapter controls, not native evidence."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.row = locales.resolve('ja')
        self.proof = {'schema': 1, 'status': 'PASS', 'nativeReadbackStatus': 'PASS',
            'actualSwitchValue': '1', 'beforeSwitchValue': '0',
            'publicAppCheckpoint': 'l10n-initial-library', 'publicAppEvidenceFile': 'concept-a-evidence.json',
            'publicAppReduceTransparency': True, 'publicAppLocale': self.row['apple_locale'],
            'language': self.row['language'], 'storeLocale': self.row['store_locale'], 'appleLocale': self.row['apple_locale'],
            'preferencesLaunchArguments': ['-AppleLanguages', '(ja)', '-AppleLocale', self.row['apple_locale']],
            'actualNavigationIdentifiers': ['com.apple.settings.accessibility', 'DISPLAY_AND_TEXT'],
            'actualSwitchIdentifier': 'REDUCE_TRANSPARENCY',
            'path': ['Accessibility', 'Display & Text Size', 'Reduce Transparency'],
            'actualNavigationLabels': ['STRUCTURAL route 0', 'STRUCTURAL route 1'], 'actualSwitchLabel': 'STRUCTURAL toggle',
            'actualSwitchFrame': {'x': 10, 'y': 200, 'width': 40, 'height': 60},
            'toggleTapAttempts': [{'afterValue': '1'}],
            'method': 'real native Settings UI leaf control with bounded observed-OFF retries, not private defaults'}
        for index, identifier in enumerate(self.proof['actualNavigationIdentifiers']):
            text = f"Button, STRUCTURAL, identifier: '{identifier}', label: 'STRUCTURAL route {index}'"
            self.pair('settings-route-' + str(index), text)
        for suffix, value in (('before', '0'), ('after', '1')):
            self.pair('settings-reduce-transparency-' + suffix,
                "Switch, STRUCTURAL, identifier: 'REDUCE_TRANSPARENCY', label: 'STRUCTURAL toggle', value: " + value)
        (self.root / 'concept-a-evidence.json').write_text(json.dumps([{'checkpoint': 'l10n-initial-library',
            'state': {'reduceTransparency': True, 'locale': self.row['apple_locale'], 'fixtureMode': False,
                      'readReady': True, 'libraryLoaded': True, 'setupErrors': []}}]), encoding='utf-8')

    def tearDown(self):
        self.temp.cleanup()

    def pair(self, stem, text):
        (self.root / (stem + '.txt')).write_text('STRUCTURAL ONLY, NOT A NATIVE CAPTURE\n' + text + '\n' + '-' * 120, encoding='utf-8')
        info = PngImagePlugin.PngInfo()
        info.add_text('Title', 'STRUCTURAL BLANK CONTROL ONLY, NOT NATIVE UI')
        Image.new('RGB', (1206, 2622)).save(self.root / (stem + '.png'), pnginfo=info)

    def validate(self, proof=None):
        (self.root / 'concept-a-system-settings.json').write_text(json.dumps(proof or self.proof), encoding='utf-8')
        return collector.validate_settings(self.root, self.row)

    def test_exact_observed_identifier_label_and_target_locale_shape(self):
        self.assertEqual(self.validate()['status'], 'PASS')  # Isolated structural gate only.

    def test_english_pin_or_guessed_label_or_provisional_status_cannot_pass(self):
        for change in ({'preferencesLaunchArguments': ['-AppleLanguages', '(en)', '-AppleLocale', 'en_US']},
                       {'actualNavigationLabels': ['UNOBSERVED', 'STRUCTURAL route 1']},
                       {'actualSwitchLabel': 'UNOBSERVED'}, {'actualSwitchIdentifier': 'OTHER'},
                       {'actualNavigationIdentifiers': ['OTHER', 'DISPLAY_AND_TEXT']},
                       {'status': 'PENDING_PUBLIC_APP_READBACK'}, {'publicAppLocale': 'en_US'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.validate({**self.proof, **change})

    def test_declaration_cannot_override_actual_saved_switch_value(self):
        path = self.root / 'settings-reduce-transparency-after.txt'
        path.write_text(path.read_text(encoding='utf-8').replace('value: 1', 'value: 0'), encoding='utf-8')
        with self.assertRaises(ValueError):
            self.validate()


@unittest.skipUnless(EVIDENCE, 'Immutable smoke-3 evidence not supplied; native acceptance still NOT RUN')
class RetainedFailureDiagnostics(unittest.TestCase):
    def test_ar_observed_bidi_menu_not_old_unisolated_template(self):
        root = Path(EVIDENCE) / 'ar'
        tree = (root / 'stills/concept-a-l10n-failure.txt').read_text(encoding='utf-8')
        lines = [line for line in tree.splitlines() if line.lstrip().startswith('Button,')]
        state = collector.observed_state(collector.v4.load_evidence(root), 'v4-month-viewport-0')
        titles = [row['title'] for row in state['months'] if row['month'] in ('2026-11', '2026-10', '2026-09')]
        self.assertEqual(len(titles), 3)
        menus = [collector.native_ax_quoted(line, 'label') for line in lines if '\u2068' in line
                 and any(title in (collector.native_ax_quoted(line, 'label') or '') for title in titles)]
        self.assertEqual(len(menus), 3)
        self.assertTrue(all('\u2069' in label for label in menus))
        for label in menus:
            unisolated = label.replace('\u2068', '').replace('\u2069', '')
            self.assertNotIn(unisolated, [collector.native_ax_quoted(line, 'label') for line in lines])
        failure = json.loads((root / 'localized-failure.json').read_text(encoding='utf-8'))
        self.assertIn('Real months list must accept a bounded user scroll', json.dumps(failure))

    def test_ja_real_row_and_menu_share_prefix_but_are_distinct(self):
        tree = (Path(EVIDENCE) / 'ja/stills/concept-a-l10n-failure.txt').read_text(encoding='utf-8')
        labels = [collector.native_ax_quoted(line, 'label') for line in tree.splitlines() if line.lstrip().startswith('Button,')]
        for title in ('2026年10月', '2026年11月'):
            menu = title + 'の操作'
            candidates = [label for label in labels if label and label.startswith(title)]
            self.assertEqual(len(candidates), 2)
            self.assertIn(menu, candidates)
            self.assertEqual(len([label for label in candidates if label != menu]), 1)

    def test_de_full_values_are_genuinely_truncated_and_old_proof_is_not_promoted(self):
        root = Path(EVIDENCE) / 'de'
        game = json.loads((root / 'concept-a-games-round.json').read_text(encoding='utf-8'))
        tree = (root / 'screenshots/concept-a-games.txt').read_text(encoding='utf-8')
        self.assertTrue(any(not any(value in line for line in tree.splitlines()) for value in game['matchedValues']))
        self.assertIn('Paar gefunden, Bil...', tree)
        with self.assertRaises(ValueError):
            collector.validate_game_card_readback(root, game, game['matchedPrefix'])
        original = json.loads((root / 'capture_provenance.json').read_text(encoding='utf-8'))
        self.assertEqual(original['status'], 'FAIL')

    def test_observed_system_dialogs_remain_english_not_language_pass(self):
        for language in ('de', 'ar', 'ja'):
            root = Path(EVIDENCE) / language
            path = root / ('localized-final-system-alert.txt' if language == 'de' else 'localized-vault-system-alert.txt')
            actual = collector.parse_native_dialog(path.read_text(encoding='utf-8'), 2 if language == 'de' else 5)
            self.assertEqual(set(actual['buttonLabels']), {'Delete', 'Don’t Allow'})
            self.assertTrue(actual['title'].startswith('Allow'))


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    print(json.dumps({'status': 'PASS' if result.wasSuccessful() else 'FAIL', 'tests': result.testsRun,
        'skips': len(result.skipped), 'scope': 'offline structural and retained-failure diagnosis only',
        'native_verification': 'NOT RUN', 'source_visual_approval': 'NOT RUN'}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
