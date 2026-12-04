#!/usr/bin/env python3
"""Actual smoke04 wire replays and source controls; NOT native/visual approval."""
import inspect
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch

import concept_a_3b_contract as contract
import concept_a_locales as locales
import audit_concept_a_localized_1320 as auditor
import run_concept_a_l10n_shard as runner


def restore_legacy_held_scope(source):
    """Remove only the exact localized guards for legacy-byte preservation tests."""
    before = '''        let beforeHeld: [String: Any]? = isConceptALocalized
            ? try conceptAObserve((still ?? "localized-held") + "-before-held") : nil
        if let beforeHeld {
            let feed = beforeHeld["feedV4"] as? [String: Any] ?? [:]
            try conceptAV4Require(feed["loadState"] as? String == "ready" &&
                feed["isCommitting"] as? Bool == false && feed["gesturePhase"] as? String == "idle" &&
                feed["gestureSuspended"] as? Bool == false,
                "Actual current feed must be ready and idle before one held physical gesture")
        }
'''
    after = '''        if let beforeHeld {
            try conceptALocalizedAwaitHeldCommit(direction, before: beforeHeld, beforeIndex: before,
                                                name: still ?? "localized-held")
        } else {
            pause(1)
            XCTAssertEqual(feedPosition(), before + (direction == "down" ? -1 : 1), "Actual feed decision/navigation must advance")
        }
'''
    legacy = '''        pause(1)
        XCTAssertEqual(feedPosition(), before + (direction == "down" ? -1 : 1), "Actual feed decision/navigation must advance")
'''
    if source.count(before) != 1 or source.count(after) != 1:
        raise AssertionError('Localized held wrapper changed outside its exact source contract')
    source = source.replace(before, '').replace(after, legacy)
    start = '\n    /// Observe the actual result of one input; preserve post-release pixels/AX\n'
    end = '    private func requestStill('
    prefix, extra = source.split(start, 1)
    _, suffix = extra.split(end, 1)
    return prefix + end + suffix


class Smoke04Controls(unittest.TestCase):
    def actual_root(self):
        root = Path(os.environ['GALERIQ_3B_SMOKE04_ROOT'])
        self.assertTrue((root / 'de/content-size.txt').is_file())
        return root

    def test_actual_simctl_wire_is_not_the_command_spelling(self):
        raw = (self.actual_root() / 'de/content-size.txt').read_bytes()
        self.assertEqual(raw, b'extra-Small\n')
        self.assertEqual(contract.text_size_policy('de'), ('extra-small', 'UICTContentSizeCategoryXS'))
        self.assertEqual(contract.text_size_readback('de'), raw.decode().strip())
        self.assertNotEqual(contract.text_size_readback('de'), contract.text_size_policy('de')[0])
        for bad in ('extra-small', 'EXTRA-SMALL', 'extra-SMALL', 'small', 'medium', ''):
            self.assertNotEqual(contract.text_size_readback('de'), bad)

    def test_real_runner_replays_actual_setup_output_before_app_test(self):
        retained = self.actual_root() / 'de'
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
            root = Path(tmp)
            fixture = root / 'fixture'
            fixture.mkdir()
            (fixture / 'fixture-manifest.json').write_bytes((retained / 'fixture-manifest.json').read_bytes())
            (root / 'xcode.txt').write_bytes((retained / 'xcode.txt').read_bytes())
            device = root / 'device.json'
            device.write_bytes((retained / 'device.json').read_bytes())
            calls = []
            def actual_setup_replay(*args, **kwargs):
                calls.append(tuple(str(a) for a in args))
                output = kwargs.get('output')
                if output and Path(output).name in ('simulator-languages.txt', 'simulator-region.txt', 'content-size.txt'):
                    Path(output).write_bytes((retained / Path(output).name).read_bytes())
                if 'status_bar' in args:
                    raise RuntimeError('OFFLINE STOP: readback passed, no native command executed')
            row = next(c for s in locales.plan('de-DE')['include'] for c in s['captures'])
            with patch.object(runner, 'run', side_effect=actual_setup_replay), patch.object(runner.subprocess, 'run') as post:
                post.return_value.returncode = 0
                post.return_value.stdout = '(de)\n'
                post.return_value.stderr = ''
                result = runner.capture(row, root, root / 'derived', fixture, 'OFFLINE-NO-SIMULATOR', device)
            self.assertTrue(any('status_bar' in c for c in calls), result['errors'])
            self.assertTrue(any(c[-2:] == ('content_size', 'extra-small') for c in calls))
            self.assertFalse(any('install' in c for c in calls))
            self.assertEqual(result['status'], 'FAIL')  # The deliberate offline stop is never a native PASS.

    def test_collector_and_independent_auditor_keep_exact_wire_and_uikit_category(self):
        source = inspect.getsource(contract.validate)
        self.assertIn('text_size_readback(', source)
        self.assertIn('proof.get(\'preferredContentSizeCategory\') == app_category', source)
        raw = (self.actual_root() / 'de/content-size.txt').read_text(encoding='utf-8')
        auditor.independent_text_size('de', raw, 'UICTContentSizeCategoryXS')
        for wire, category in ((raw, 'UICTContentSizeCategoryM'), ('extra-small\n', 'UICTContentSizeCategoryXS'),
                               ('extra-SMALL\n', 'UICTContentSizeCategoryXS'), ('medium\n', 'UICTContentSizeCategoryXS')):
            with self.subTest(wire=wire, category=category), self.assertRaisesRegex(ValueError, 'text-size'):
                auditor.independent_text_size('de', wire, category)
        self.assertIn('independent_text_size(', inspect.getsource(auditor.independent_3b))

    def test_failed_arabic_wire_does_not_prove_commit_or_invent_position_field(self):
        rows = json.loads((self.actual_root() / 'ar/concept-a-evidence.json').read_text(encoding='utf-8'))
        self.assertEqual(rows[-1]['checkpoint'], 'l10n-feed-loaded')
        state = rows[-1]['state']
        self.assertEqual(state['eventCount'], 0)
        self.assertEqual(state['basketIDs'], [])
        self.assertEqual(state['feedV4']['loadState'], 'ready')
        self.assertNotIn('feedPosition', state)
        self.assertFalse(any('post-release' in r['checkpoint'] for r in rows))

    def test_feed_direction_is_physical_not_marketing_mirrored_in_test09(self):
        swift = (locales.ROOT / 'PhotoMaidUITests/AppStoreCaptureTests.swift').read_text(encoding='utf-8')
        body = re.search(r'^    func test09ConceptALocalizedStoreScreenshots\b.*?^    }', swift, re.M | re.S)[0]
        self.assertIn('holdSwipe("left", still: "concept-a-l10n-swipe"', body)
        self.assertNotIn('rtl ? "right" : "left"', body)
        self.assertNotIn('l10n-reversed-gesture-undone', body)
        self.assertIn('holdSwipe("right", still: "concept-a-l10n-later-swipe"', body)
        helper = re.search(r'^    private func conceptALocalizedAwaitHeldCommit\b.*?^    }', swift, re.M | re.S)[0]
        for token in ('beforeEvents + expectedEventDelta', 'afterIndex == beforeIndex + 1', '"markedForCleanup"', '"later"',
                      'feed["assetID"] as? String == nextID', 'feed["loadState"] as? String == "ready"',
                      'conceptAV4Still(', 'try conceptAV4Require(passed', '"post-release"'):
            self.assertIn(token, helper)
        self.assertLess(helper.index('conceptAV4Still('), helper.index('try conceptAV4Require(passed'))
        self.assertNotIn('thenDragTo:', helper)  # Never repeats an input to hide a missing commit.
        hold = re.search(r'^    private func holdSwipe\b.*?^    }', swift, re.M | re.S)[0]
        self.assertIn('let beforeHeld: [String: Any]? = isConceptALocalized', hold)
        self.assertIn('conceptALocalizedAwaitHeldCommit(', hold)


if __name__ == '__main__':
    unittest.main(verbosity=2)
