#!/usr/bin/env python3
"""Replay real smoke-02 wire shapes; source checks, NOT native execution/VQA.

The failed native attempt emitted no `feedPosition` JSON member. Feed position
is an existing localized accessibility label, already parsed by feedPosition().
Never manufacture a JSON value or weaken one-event/one-position advancement.
"""
import json
import os
from pathlib import Path
import re
import unittest

import concept_a_3b_contract as contract
import concept_a_locales as locales


def localized_helper():
    source = (locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
    body = re.search(r'^    func test09ConceptALocalizedStoreScreenshots\b.*?^    }', source, re.M | re.S)[0]
    return body.split('        func localizedDecision(', 1)[1].split('\n        do {', 1)[0]


def require_actual_integer_reads(helper, observed):
    """Check the helper's real JSON read expressions against emitted native data."""
    reads = re.findall(r'\b(?:before|state)\["([^"]+)"\] as\? Int', helper)
    if not reads:
        raise AssertionError('Exact native event-count reads must remain')
    for key in reads:
        if key not in observed or type(observed[key]) is not int:
            raise AssertionError('Integer field not actually emitted: ' + key)


class Smoke02Controls(unittest.TestCase):
    def actual_roots(self):
        path = os.environ.get('GALERIQ_3B_SMOKE02_ROOT')
        if not path:
            self.skipTest('Real smoke-02 retained evidence required; NOT new native approval')
        return [Path(path) / language for language in ('de', 'ar', 'ja')]

    def test_actual_ready_observations_satisfy_every_helper_integer_read(self):
        for root in self.actual_roots():
            provenance = json.loads((root / 'capture_provenance.json').read_text(encoding='utf-8'))
            self.assertEqual(provenance['run']['run_id'], '47301613789')
            self.assertEqual(provenance['run']['run_attempt'], '1')
            self.assertEqual(provenance['run']['commit'], '3954ca862ee02411eda375de33c4320bf3c0196d')
            rows = json.loads((root / 'concept-a-evidence.json').read_text(encoding='utf-8'))
            ready = [row for row in rows if row['checkpoint'] in
                     ('l10n-first-trash-drag-ready', 'l10n-second-trash-drag-ready')]
            self.assertEqual(len(ready), 1)
            state = ready[0]['state']
            self.assertEqual(state['feedV4']['loadState'], 'ready')
            self.assertNotIn('feedPosition', state)
            self.assertIs(type(state['eventCount']), int)
            with self.subTest(language=root.name):
                require_actual_integer_reads(localized_helper(), state)

    def test_old_nonexistent_field_is_rejected_by_real_wire_replay(self):
        for root in self.actual_roots():
            rows = json.loads((root / 'concept-a-evidence.json').read_text(encoding='utf-8'))
            for row in rows:
                if row['checkpoint'].endswith('-trash-drag-ready'):
                    with self.subTest(language=root.name), self.assertRaisesRegex(AssertionError, 'feedPosition'):
                        require_actual_integer_reads('before["eventCount"] as? Int; before["feedPosition"] as? Int', row['state'])

    def test_position_uses_existing_real_localized_ax_not_a_json_member(self):
        helper = localized_helper()
        self.assertIn('let beforeIndex = feedPosition()', helper)
        self.assertIn('let afterIndex = feedPosition()', helper)
        self.assertIn('beforeIndex > 0', helper)
        self.assertIn('afterIndex == beforeIndex + 1', helper)
        self.assertIn('"afterIndex": afterIndex', helper)
        self.assertNotIn('["feedPosition"]', helper)
        self.assertIn('state["eventCount"] as? Int == beforeEvents + 1', helper)
        self.assertIn('feed["assetID"] as? String == nextID', helper)
        self.assertIn('== disposition', helper)
        self.assertEqual(helper.count('thenDragTo:'), 1)

    def test_stage_identifier_is_observed_in_every_real_native_hierarchy(self):
        helper = localized_helper()
        match = re.search(r'let stage = e\("([^"]+)"\)', helper)
        self.assertIsNotNone(match, 'Use the existing real stage resolver, not an invented child ID')
        for root in self.actual_roots():
            tree = (root / 'screenshots/concept-a-swipe.txt').read_text(encoding='utf-8').split('Path to element:', 1)[0]
            self.assertIn("identifier: '" + match[1] + "'", tree)
            self.assertNotIn("identifier: 'feed.media.stage'", tree)

    def test_actual_de_ar_ja_ax_positions_match_existing_locale_aware_parser(self):
        catalog = json.loads((locales.ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
        swift = (locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
        parser = re.search(r'^    private func feedPosition\(\).*?^    }', swift, re.M | re.S)[0]
        for token in ('CharacterSet.decimalDigits.inverted', 'format.range(of:"%2$")',
                      'format.range(of:"%1$")', 'digits.last : digits.first', '.wholeNumberValue'):
            self.assertIn(token, parser)
        for root in self.actual_roots():
            tree = (root / 'screenshots/concept-a-swipe.txt').read_text(encoding='utf-8').split('Path to element:', 1)[0]
            leaves = [line for line in tree.splitlines() if "identifier: 'feed.position'" in line
                      and line.lstrip().startswith('StaticText,')]
            self.assertEqual(len(leaves), 1)
            label = contract.quoted(leaves[0], 'label')
            digits = re.findall(r'\d+', label)
            self.assertEqual(len(digits), 2)
            fmt = catalog['feed_position']['localizations'][root.name]['stringUnit']['value']
            total_first = '%2$' in fmt and '%1$' in fmt and fmt.index('%2$') < fmt.index('%1$')
            current = int(digits[-1] if total_first else digits[0])
            with self.subTest(language=root.name, actual_label=label):
                self.assertEqual(current, 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
