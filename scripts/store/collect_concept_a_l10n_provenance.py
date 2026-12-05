#!/usr/bin/env python3
"""Fail-closed, per-Store-locale native Concept A source/provenance collector.

One test09/XCTest result, all 12 approved r5 native UI PNGs, the original dial export, and
37 actual PhotoKit resources. Never substitute an English native test07/08
report or a finished Store export. Independent system-dialog visual/language
approval and completed exact-attempt API readback are explicitly NOT RUN.
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import sys
import unicodedata

from PIL import Image

import build_concept_a_v4_fixture as fixture_builder
import collect_concept_a_v4_provenance as v4
import concept_a_locales
import concept_a_3b_contract as three_b
import concept_a_editor_rail as editor_rail

BRANCH = 'hermes/store-concept-a-en'
TEST = 'AppStoreCaptureTests/test09ConceptALocalizedStoreScreenshots'
# This is an independent closed source allowlist, checked against BOTH slot
# sources and detail sources in the approved r5 master. Never quietly replace
# the filled vault, post-swipe pill, progress cells or finished Smart Review.
SCREENS = ('concept-a-swipe', 'concept-a-large-files', 'concept-a-duplicates',
           'concept-a-trash', 'concept-a-delete-confirm', 'concept-a-vault',
           'concept-a-later', 'concept-a-v4-months', 'concept-a-v4-smart-review',
           'concept-a-collage', 'concept-a-editor', 'concept-a-games')
KEYS = ('feed_title_all', 'large_files', 'duplicates', 'basket_empty_media',
        'basket_confirm_media_action', 'vault2_media', 'feed_title_all', 'months_title',
        'ana2_stage_finished', 'col_stage', 'edit_filter_warm', 'memory_matched')
SHA = re.compile(r'[0-9a-f]{64}\Z')


def approved_sources():
    master = concept_a_locales.ROOT / 'app-store/concepts/A/r5-copy-en.json'
    design = json.loads(master.read_text(encoding='utf-8'))
    need(design.get('schema') == 2 and design.get('locale') == 'en-US'
         and design.get('language') == 'en' and type(design.get('slots')) is list
         and len(design['slots']) == 10, 'Approved r5 English master must contain ten slots')
    names = [name for slot in design['slots'] for name in
             [slot['source']] + [detail['source'] for detail in slot.get('details', [])]]
    need(len(names) > len(SCREENS) and set(names) == {name + '.png' for name in SCREENS},
         'Approved r5 slot AND detail source set differs from the 12 required genuine native states')
    return {'status': 'PASS', 'master_sha256': digest(master), 'sources': list(SCREENS)}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def local_file(root, name):
    path = v4.safe_file(root, name)
    return path


def load(root, name):
    return fixture_builder.load_json(local_file(root, name))


def observed_state(observations, name):
    """Read the final emitted poll, never the first poll or an earlier success.

    conceptAWait logs every observation under one checkpoint name. The final
    sample must itself be ready and genuine; v4.checkpoint enforces that.
    """
    return v4.checkpoint(observations, name)[1]


def validate_pins(root, row):
    need(os.environ.get('GITHUB_REF_NAME') == BRANCH, 'Actual branch differs from manual l10n branch')
    need(os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch', 'Localized capture must be an explicitly dispatched QA run')
    sha = os.environ.get('GITHUB_SHA')
    need(type(sha) is str and re.fullmatch('[0-9a-f]{40}', sha) is not None, 'Literal GitHub commit required')
    run = v4.positive_string(os.environ.get('GITHUB_RUN_ID'), 'GITHUB_RUN_ID')
    attempt = v4.positive_string(os.environ.get('GITHUB_RUN_ATTEMPT'), 'GITHUB_RUN_ATTEMPT')
    repository = os.environ.get('GITHUB_REPOSITORY')
    need(type(repository) is str and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) is not None,
         'Actual GitHub repository required')
    for var, expected in (('CAPTURE_STORE_LOCALE', row['store_locale']),
                          ('CAPTURE_LOCALE', row['language']),
                          ('CAPTURE_APPLE_LOCALE', row['apple_locale']),
                          ('CAPTURE_MODE', 'concept-a-l10n')):
        need(os.environ.get(var) == expected, 'Wrong literal runner locale pin: ' + var)
    declared = load(root, 'locale-map.json')
    need(declared == row, 'Saved locale mapping differs from closed project mapping')
    aliases = load(root, 'store-locale-binding.json')
    stores = aliases.get('store_locales')
    need(aliases.get('schema') == 1 and type(stores) is list and bool(stores) and len(stores) == len(set(stores))
         and row['store_locale'] in stores and all(concept_a_locales.resolve(s)['language'] == row['language'] for s in stores)
         and aliases.get('native_capture_store_locale') == row['store_locale']
         and aliases.get('native_capture_region') == row['region']
         and aliases.get('native_capture_apple_locale') == row['apple_locale']
         and aliases.get('requested_store_regions') == {s: concept_a_locales.resolve(s)['region'] for s in stores}
         and aliases.get('copy_status') == 'NOT RUN; separate Store-locale marketing copy',
         'Region-sharing must be explicit and may not claim own-region native capture or completed Store copy')
    return {'status': 'PASS', 'commit': sha, 'branch': BRANCH, 'run_id': run, 'run_attempt': attempt,
            'repository': repository,
            'workflow_url': f'https://github.com/{repository}/actions/runs/{run}/attempts/{attempt}',
            **row, 'store_locales': stores,
            'store_locale_binding_sha256': digest(local_file(root, 'store-locale-binding.json'))}


def validate_fixture(root, sources, allowlist, fixture_root):
    roles, registry_hash, allow_hash = fixture_builder.load_sources(sources, allowlist)
    fixture = load(root, 'fixture-manifest.json')
    records = v4.validate_fixture_metadata(fixture,
        fixture_builder.load_json(sources / 'manifest.json'), fixture_builder.load_json(allowlist),
        registry_hash, allow_hash)
    files = v4.verify_fixture_files(fixture_root, fixture, records, sources)
    need(digest(local_file(root, 'fixture-manifest.json')) == digest(fixture_root / 'fixture-manifest.json'),
         'Actual imported fixture manifest differs from the verified 37 inputs')
    need(len(roles) == 15 and files['actual_files'] == 37, '15 approved originals / 37 real derivatives required')
    return fixture, {'status': 'PASS', 'manifest_sha256': digest(fixture_root / 'fixture-manifest.json'),
                     'original_manifest_sha256': registry_hash, 'allowlist_sha256': allow_hash,
                     'originals': len(roles), 'actual_files': 37, 'images': 35, 'videos': 2,
                     'full_video_decode': files['independent_video_full_decode']}


def native_ax_quoted(line, field):
    """Read a saved AX text field, never an identifier containing a label."""
    match = re.search(r'\b' + re.escape(field) + r''':\s*(['"])((?:\\.|(?!\1).)*)\1''', line)
    return re.sub(r'\\(.)', r'\1', match[2]) if match else None


def validate_game_card_readback(root, game, prefix):
    """Bind full native property values to unique Buttons in the saved tree.

    XCTest debugDescription visibly truncates DE card values. The independent
    property receipt retains them; a truncated tree alone cannot supply a value.
    """
    ids, values, cards = (game.get(key) for key in ('matchedCardIDs', 'matchedValues', 'matchedCardAX'))
    need(type(ids) is list and 6 <= len(ids) <= 24 and len(ids) % 2 == 0
         and all(type(i) is str and re.fullmatch(r'memory\.card\.[0-9]+', i) for i in ids)
         and len(set(ids)) == len(ids) and ids == sorted(ids)
         and type(values) is list and len(values) == len(ids)
         and all(type(v) is str and v.startswith(prefix) for v in values)
         and game.get('matchedPrefix') == prefix
         and type(cards) is list and len(cards) == len(ids)
         and game.get('matchedCardReadbackMethod') == 'full native XCUIElement properties; saved debugDescription may truncate value',
         'Full actual matched-card property receipt required; an inferred or truncated value is not evidence')
    screenshot = local_file(root, 'screenshots/concept-a-games.png')
    ax_path = local_file(root, 'screenshots/concept-a-games.txt')
    need(game.get('screenshotSHA256') == digest(screenshot) and game.get('sourceAXSHA256') == digest(ax_path),
         'Full game readback must bind the exact native screenshot and saved AX bytes')
    tree = ax_path.read_text(encoding='utf-8').splitlines()
    for identifier, value, card in zip(ids, values, cards):
        need(type(card) is dict and card.get('identifier') == identifier and card.get('value') == value
             and card.get('exists') is True and card.get('enabled') is False and card.get('selected') is True
             and type(card.get('elementType')) is int and card['elementType'] > 0
             and type(card.get('label')) is str and card['label'].strip(),
             'Actual selected disabled matched-card property identity differs')
        lines = [line for line in tree if line.lstrip().startswith('Button,')
                 and native_ax_quoted(line, 'identifier') == identifier]
        need(len(lines) == 1, 'Each matched card must bind exactly one saved native Button: ' + identifier)
        line = lines[0]
        need(native_ax_quoted(line, 'label') == card['label'] and ', Selected' in line and ', Disabled' in line,
             'Saved native matched-card role, label or selected/disabled state differs')
        actual = re.search(r'\bvalue:\s*(.*?)(?:, Selected|, Disabled|$)', line)
        need(actual is not None, 'Saved matched-card Button has no native value')
        rendered = actual[1]
        need(rendered == value or (rendered.endswith('...') and len(rendered[:-3]) > len(prefix)
                                   and value.startswith(rendered[:-3])),
             'Saved native value is neither the full property value nor its genuine truncated prefix')
        match = re.search(r'\{\{\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*\},\s*\{\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\}\}', line)
        need(match is not None, 'Native matched-card Button frame absent')
        frame = card.get('frame')
        v4.rect(frame, 'full actual matched-card point frame')
        observed = tuple(map(float, match.groups()))
        expected = tuple(frame[k] for k in ('x', 'y', 'width', 'height'))
        need(all(abs(a - b) <= 0.11 for a, b in zip(observed, expected))
             and observed[0] >= 0 and observed[1] >= 0 and observed[2] > 0 and observed[3] > 0
             and observed[0] + observed[2] <= 402.5 and observed[1] + observed[3] <= 874.5,
             'Actual full matched-card frame must equal the saved on-screen native Button')
    return {'status': 'PASS', 'full_property_cards': len(cards), 'source_ax_sha256': digest(ax_path),
            'screenshot_sha256': digest(screenshot), 'visual_approval': 'NOT RUN'}


def validate_settings(root, row):
    proof = load(root, 'concept-a-system-settings.json')
    need(proof.get('schema') == 1 and proof.get('status') == 'PASS' and
         proof.get('nativeReadbackStatus') == 'PASS' and proof.get('actualSwitchValue') == '1' and
         proof.get('publicAppCheckpoint') == 'l10n-initial-library' and
         proof.get('publicAppEvidenceFile') == 'concept-a-evidence.json' and
         proof.get('publicAppReduceTransparency') is True and
         proof.get('publicAppLocale') == row['apple_locale'] and
         proof.get('language') == row['language'] and proof.get('storeLocale') == row['store_locale'] and
         proof.get('appleLocale') == row['apple_locale'] and
         proof.get('preferencesLaunchArguments') == ['-AppleLanguages', '(' + row['language'] + ')', '-AppleLocale', row['apple_locale']] and
         proof.get('actualNavigationIdentifiers') == ['com.apple.settings.accessibility', 'DISPLAY_AND_TEXT'] and
         proof.get('actualSwitchIdentifier') == 'REDUCE_TRANSPARENCY' and
         proof.get('path') == ['Accessibility', 'Display & Text Size', 'Reduce Transparency'] and
         proof.get('method') == 'real native Settings UI leaf control with bounded observed-OFF retries, not private defaults',
         'Actual per-language native accessibility Settings readback or locale pin missing')
    labels = proof.get('actualNavigationLabels')
    need(type(labels) is list and len(labels) == 2 and all(type(label) is str and label.strip() for label in labels)
         and type(proof.get('actualSwitchLabel')) is str and proof['actualSwitchLabel'].strip(),
         'Settings route/switch must bind actually observed labels, not translated guesses')
    for index, identifier in enumerate(proof['actualNavigationIdentifiers']):
        route = local_file(root, f'settings-route-{index}.txt').read_text(encoding='utf-8').splitlines()
        matches = [line for line in route if line.lstrip().startswith('Button,')
                   and native_ax_quoted(line, 'identifier') == identifier]
        need(len(matches) == 1 and native_ax_quoted(matches[0], 'label') == labels[index],
             'Actual Settings route label must bind one saved native Button with the observed identifier')
    for suffix, value in (('before', proof.get('beforeSwitchValue')), ('after', '1')):
        tree = local_file(root, 'settings-reduce-transparency-' + suffix + '.txt').read_text(encoding='utf-8').splitlines()
        need(value in ('0', '1') and any(line.lstrip().startswith('Switch,')
             and native_ax_quoted(line, 'identifier') == proof['actualSwitchIdentifier']
             and native_ax_quoted(line, 'label') == proof['actualSwitchLabel']
             and re.search(r'\bvalue:\s*' + value + r'(?:,|\s*$)', line) for line in tree),
             'Actual Settings switch identity, label and value must bind its saved native tree')
    frame = proof.get('actualSwitchFrame')
    need(type(frame) is dict and all(type(frame.get(k)) in (int, float) for k in ('x', 'y', 'width', 'height')) and
         frame['width'] > 0 and frame['height'] > 0, 'Actual native Settings switch frame absent')
    attempts = proof.get('toggleTapAttempts')
    need(type(attempts) is list and len(attempts) <= 3 and
         (proof.get('beforeSwitchValue') == '1' or
          (proof.get('beforeSwitchValue') == '0' and bool(attempts) and
           attempts[-1].get('afterValue') == '1')),
         'Settings switch must be observed ON already or changed through a bounded real tap')
    observations = v4.load_evidence(root)
    initial = observed_state(observations, proof['publicAppCheckpoint'])
    need(type(initial) is dict and initial.get('reduceTransparency') is True and
         initial.get('locale') == row['apple_locale'] and
         initial.get('reduceTransparency') == proof['publicAppReduceTransparency'] and
         initial.get('locale') == proof['publicAppLocale'],
         'Native Settings PASS must bind the actual saved public PhotoMaid readback')
    evidence = {}
    for relative in ('settings-route-0.txt', 'settings-route-0.png',
                     'settings-route-1.txt', 'settings-route-1.png',
                     'settings-reduce-transparency-before.txt', 'settings-reduce-transparency-before.png',
                     'settings-reduce-transparency-after.txt', 'settings-reduce-transparency-after.png'):
        path = local_file(root, relative)
        if relative.endswith('.png'):
            with Image.open(path) as image:
                image.load()
                need(image.format == 'PNG' and image.size == (1206, 2622),
                     'Native Settings before/after PNG format or device dimensions changed: ' + relative)
        else:
            need(path.stat().st_size > 100, 'Native Settings AX tree empty: ' + relative)
        evidence[relative] = digest(path)
    return {'status': 'PASS', 'native_settings_proof_sha256': digest(local_file(root, 'concept-a-system-settings.json')),
            'native_evidence_sha256': evidence,
            'public_app_readback_status': 'PASS only when initial and Trash native observations independently report reduceTransparency=true'}


def pill_action_matches(text, expected, language):
    """OCR comparison only; never modifies native pixels or certifies VQA.

    Real DE smoke pixels contain Ändern while Vision emitted Andern. Fold
    combining marks only for the German action, never a date or a count.
    """
    if not isinstance(text, str) or not isinstance(expected, str) or not expected:
        return False
    if expected.casefold() in text.casefold():
        return True
    if language != 'de':
        return False
    def fold(value):
        return ''.join(c for c in unicodedata.normalize('NFD', value.casefold())
                       if unicodedata.category(c) != 'Mn')
    return fold(expected) in fold(text)


def known_notification_present(text):
    """Known retained JA obstruction, not a general source-visual certificate."""
    need(type(text) is str, 'Actual immutable OCR text required')
    return re.search(r'apple\s*intelligence', text, flags=re.IGNORECASE) is not None


def validate_notification_preflight(root, basename, before):
    proof = load(root, basename + '.json')
    need(proof.get('schema') == 1
         and proof.get('method') == 'native SpringBoard notification preflight outside acquisition loop'
         and type(proof.get('initiallyPresent')) is bool
         and type(proof.get('remainingBannerCount')) is int and proof['remainingBannerCount'] == 0
         and type(proof.get('waitStarted')) in (int, float) and type(proof.get('verifiedAt')) in (int, float)
         and 0 < proof['waitStarted'] <= proof['verifiedAt'] < before
         and proof.get('systemAXFile') == basename + '.txt'
         and proof.get('independentSourceVisualQA') == 'NOT RUN',
         'Actual no-banner preflight must precede the held gesture')
    path = local_file(root, proof['systemAXFile'])
    tree = path.read_text(encoding='utf-8')
    need(digest(path) == proof.get('systemAXSHA256') and 'NotificationShortLookView' not in tree
         and not known_notification_present(tree), 'Actual preflight system snapshot still contains a known banner')
    return {'receipt_sha256': digest(local_file(root, basename + '.json')), 'system_ax_sha256': digest(path)}


def audit_localized_months(root, screens, library):
    """V4 requires full independent image records, not the filename-to-SHA map."""
    return v4.audit_month_progress(root, {item['file']: item for item in screens}, library)


def validate_similar_scene(smart):
    need(type(smart) is dict and smart.get('schema') == 1 and smart.get('status') == 'PASS'
         and smart.get('kind') == 'similar'
         and smart.get('source') == 'screenshots/concept-a-v4-smart-review.png'
         and smart.get('noSyntheticResults') is True
         and type(smart.get('resultsButton')) is str and smart['resultsButton'].strip(),
         'Approved similar-shot scene requires actual nonempty similar groups, never a blurry grid')


def parse_native_dialog(tree, count):
    """Independently parse one saved root; do not inspect live AX indexes."""
    need(type(tree) is str and type(count) is int and count in (2, 5), 'Bounded native dialog input required')
    hierarchy = tree.split('Path to element:', 1)[0]
    lines = hierarchy.splitlines()
    roots = [line for line in lines if line.startswith(('Attributes: Alert,', 'Attributes: Sheet,'))]
    need(len(roots) == 1, 'Exactly one saved native Alert/Sheet root required')
    def label(line):
        match = re.search(r'''\blabel: (['"])((?:\\.|(?!\1).)*)\1''', line)
        need(match is not None, 'Saved native dialog label absent or unterminated')
        return re.sub(r'\\(.)', r'\1', match[2])
    title = label(roots[0])
    numbers = [int(''.join(str(unicodedata.decimal(c)) for c in token))
               for token in re.findall(r'\d+', title)]
    buttons = [label(line) for line in lines if line.lstrip().startswith('Button,')]
    need('galeriq' in title.casefold() and numbers == [count]
         and len(buttons) == len(set(buttons)) == 2 and all(b.strip() for b in buttons),
         'Native title must name GaleriQ/exact count and two distinct nonempty buttons')
    return {'title': title, 'titleNumbers': numbers, 'buttonLabels': buttons,
            'rootRole': 'Alert' if roots[0].startswith('Attributes: Alert,') else 'Sheet'}


def validate_native_dialog(root, proof, count, basename):
    need(type(proof) is dict and proof.get('schema') == 1 and proof.get('count') == count
         and proof.get('axFile') == basename + '.txt'
         and proof.get('method') == 'one native dialog debugDescription; no live descendant-index enumeration'
         and proof.get('nativeDialogLanguageVisual') == 'NOT RUN', 'Native dialog receipt contract differs')
    path = local_file(root, proof['axFile'])
    need(digest(path) == proof.get('axSHA256'), 'Actual native dialog tree hash mismatch')
    parsed = parse_native_dialog(path.read_text(encoding='utf-8'), count)
    need(all(proof.get(key) == value for key, value in parsed.items()), 'Native dialog fields differ from saved snapshot')
    v4.rect(proof.get('frame'), 'actual native dialog point frame')
    return parsed


def validate_test(root):
    summary, tree = load(root, 'summary.json'), load(root, 'tests.json')
    need(summary.get('result') == 'Passed' and summary.get('expectedFailures', 0) == 0
         and all(type(summary.get(key)) is int and summary[key] == count
         for key, count in (('passedTests', 1), ('failedTests', 0), ('skippedTests', 0), ('totalTestCount', 1)))
         and summary.get('testFailures', []) == [], 'Exactly one genuine passing unskipped native test09 required')
    device = summary.get('devicesAndConfigurations', [])
    need(type(device) is list and len(device) == 1 and
         all(type(device[0].get(key)) is int and device[0][key] == count
             for key, count in (('passedTests', 1), ('failedTests', 0), ('skippedTests', 0)))
         and device[0].get('device', {}).get('modelName') == 'iPhone 17 Pro'
         and device[0].get('device', {}).get('platform') == 'iOS Simulator', 'Wrong actual XCTest device/counters')
    cases = []
    def walk(nodes):
        need(type(nodes) is list, 'Malformed actual XCTest tree')
        for node in nodes:
            need(type(node) is dict and node.get('result', 'Passed') == 'Passed', 'Skipped or failed XCTest node')
            if node.get('nodeType') == 'Test Case':
                cases.append(node)
            if 'children' in node:
                walk(node['children'])
    walk(tree.get('testNodes'))
    need(len(cases) == 1 and cases[0].get('nodeIdentifier') == TEST + '()'
         and cases[0].get('name') == TEST.split('/')[1] + '()'
         and cases[0].get('result') == 'Passed', 'Actual XCTest leaf must be test09, not English test07/08')
    result = {'status': 'PASS', 'test': TEST, 'passed': 1, 'failed': 0, 'skipped': 0}
    receipts_path = local_file(root, 'test09ConceptALocalizedStoreScreenshots-screens.json')
    receipts = json.loads(receipts_path.read_text(encoding='utf-8'))
    need(type(receipts) is list and bool(receipts), 'Actual native screen receipts required')
    need(all(type(item) is dict and item.get('status') == 'PASS' and item.get('appearance') == 'dark'
             for item in receipts), 'Actual capture receipts may not include skipped/failed/light states')
    return result, receipts, digest(receipts_path)


def same_native_json(first, second):
    """JSON value equality without Python's True == 1 or 2.0 == 2 coercion."""
    return json.dumps(first, sort_keys=True, allow_nan=False, separators=(',', ':')) == json.dumps(
        second, sort_keys=True, allow_nan=False, separators=(',', ':'))


def validate_held_transition(before, after, direction):
    """Fresh fixture only: one new decision; Later also persists one schedule event.

    Product provenance: FeedViewModel.commit/applyDefaultLater/schedule and
    DecisionLedger.historyKind/apply. This is an exact +1/+2 contract, not a
    tolerance for repeated input or unrelated ledger changes.
    """
    need(direction in ('left', 'right'), 'Only physical Trash/standard Later is a held action')
    need(type(before) is dict and type(after) is dict, 'Actual before/after held states required')
    before_events, after_events = before.get('eventCount'), after.get('eventCount')
    delta = 2 if direction == 'right' else 1
    need(type(before_events) is int and before_events >= 0 and type(after_events) is int
         and after_events == before_events + delta, 'Exact action-specific held event delta required')
    first, last = before.get('feedV4'), after.get('feedV4')
    selection = before.get('selection')
    need(type(first) is dict and type(last) is dict and type(selection) is dict
         and same_native_json(selection, after.get('selection')), 'Actual unchanged held feed selection required')
    ids, asset = selection.get('assetIDs'), first.get('assetID')
    need(type(ids) is list and all(type(value) is str and value for value in ids)
         and len(ids) == len(set(ids)) and type(asset) is str and asset in ids,
         'Unique actual held selection/current asset required')
    index = ids.index(asset)
    need(index + 1 < len(ids) and first.get('loadState') == 'ready'
         and first.get('isCommitting') is False and last.get('assetID') == ids[index + 1]
         and last.get('loadState') == 'ready' and last.get('isCommitting') is False,
         'Held gesture must load exactly its adjacent ready successor')
    old, new = v4.decision_map(before), v4.decision_map(after)
    need(all(type(record.get('revision')) is int and record['revision'] > 0
             for record in [*old.values(), *new.values()]), 'Every held ledger revision must be an actual integer')
    need(asset not in old and set(new) == set(old) | {asset}
         and all(same_native_json(new[key], value) for key, value in old.items()),
         'Held gesture requires exactly one new target record and unchanged existing rows')
    record = new[asset]
    disposition = 'later' if direction == 'right' else 'markedForCleanup'
    need(record.get('disposition') == disposition and type(record.get('revision')) is int
         and record['revision'] == delta, 'Wrong held decision action/revision')
    expected_keys = {'id', 'disposition', 'revision'}
    if direction == 'right':
        due = before.get('twoDaysDueDay')
        need(type(due) is str and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', due)
             and record.get('dueDay') == due, 'Held standard Later requires its actual stored two-day due date')
        try:
            dt.date.fromisoformat(due)
        except ValueError:
            need(False, 'Held standard Later has an invalid due date')
        expected_keys.add('dueDay')
    need(set(record) == expected_keys, 'Unexpected held decision fields or Trash due date')
    return {'assetID': asset, 'nextAssetID': ids[index + 1], 'expectedDisposition': disposition,
            'expectedEventDelta': delta, 'beforeEvents': before_events, 'afterEvents': after_events,
            'beforeIndex': index + 1, 'afterIndex': index + 2}


def held_ax_position(root, png, language):
    """Read visible position from the saved native AX leaf, not JSON invention."""
    path = local_file(root, png.removesuffix('.png') + '.txt')
    tree = path.read_text(encoding='utf-8').split('Path to element:', 1)[0]
    leaves = [line for line in tree.splitlines() if line.lstrip().startswith('StaticText,')
              and three_b.quoted(line, 'identifier') == 'feed.position']
    need(len(leaves) == 1, 'Exactly one saved native feed.position leaf required')
    windows = [line for line in tree.splitlines() if line.lstrip().startswith('Window (Main),')
               and three_b.quoted(line, 'identifier') == 'store.capture.concept-a-feed']
    need(len(windows) == 1, 'Exactly one saved native feed viewport required')
    viewport = v4.rect(three_b.frame_from_line(windows[0]), 'Actual saved native feed viewport')
    frame = v4.rect(three_b.frame_from_line(leaves[0]), 'Actual saved native feed.position frame')
    need(viewport == (0, 0, 402, 874) and
         viewport[0] <= frame[0] < frame[2] <= viewport[2] and
         viewport[1] <= frame[1] < frame[3] <= viewport[3],
         'Complete saved native feed.position frame must be inside its actual viewport')
    label = three_b.quoted(leaves[0], 'label')
    need(type(label) is str, 'Actual saved native position label required')
    numbers = re.findall(r'\d+', label)
    need(len(numbers) == 2, 'Actual saved localized position/count required')
    catalog = json.loads((concept_a_locales.ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
    fmt = catalog['feed_position']['localizations'][language]['stringUnit']['value']
    total_first = '%2$' in fmt and '%1$' in fmt and fmt.index('%2$') < fmt.index('%1$')
    return (int(numbers[-1]), int(numbers[0])) if total_first else (int(numbers[0]), int(numbers[-1]))


def validate_held_commit(root, observations, basename, direction, language):
    """Bind one actual input's final observation, receipt and post-release PNG/AX."""
    before_name, after_name = basename + '-before-held', basename + '-post-release'
    before_order, before = v4.checkpoint(observations, before_name)
    after_order, after = v4.checkpoint(observations, after_name)
    need(before_order < after_order, 'Held native checkpoints are out of order')
    result = validate_held_transition(before, after, direction)
    held = load(root, basename + '-post-release.json')
    need(type(held.get('schema')) is int and held['schema'] == 2 and held.get('status') == 'PASS'
         and held.get('phase') == 'post-release' and held.get('direction') == direction
         and held.get('beforeCheckpoint') == before_name and held.get('afterCheckpoint') == after_name
         and same_native_json(held.get('before'), before) and same_native_json(held.get('after'), after),
         'Exact held receipt must bind the final actual native checkpoints')
    for key in ('assetID', 'nextAssetID', 'expectedDisposition', 'expectedEventDelta',
                'beforeEvents', 'afterEvents', 'beforeIndex', 'afterIndex'):
        need(type(held.get(key)) is type(result[key]) and held[key] == result[key],
             'Held receipt disagrees with independently derived ' + key)
    for state in (before, after):
        feed = state['feedV4']
        need(feed.get('gesturePhase') == 'idle' and feed.get('gestureSuspended') is False,
             'Held native gesture must be idle and unsuspended before/after its one input')
    png = 'stills/' + after_name + '.png'
    need(held.get('afterStill') == png, 'Held receipt must retain its own unchanged post-release PNG/AX')
    path = local_file(root, png)
    with Image.open(path) as image:
        image.load()
        need(image.size == (1206, 2622) and image.mode in ('RGB', 'RGBA')
             and image.convert('RGBA').getchannel('A').getextrema() == (255, 255),
             'Real opaque full-size post-release native frame required')
    position, total = held_ax_position(root, png, language)
    need(position == result['afterIndex'] and total == len(before['selection']['assetIDs']),
         'Saved native post-release position must advance once in the actual localized label')
    return {**result, 'status': 'PASS', 'receipt_sha256': digest(local_file(root, basename + '-post-release.json')),
            'after_png_sha256': digest(path), 'after_ax_sha256': digest(local_file(root, png.removesuffix('.png') + '.txt'))}


def validate_library(root, fixture, row):
    proof = load(root, 'localized-library-proof.json')
    library = load(root, 'concept-a-library.json')
    need(proof.get('schema') == 1 and proof.get('initialLocale') == row['apple_locale']
         and proof.get('initialDirection') == ('rtl' if row['rtl'] else 'ltr'),
         'Native locale/region or actual UIWindow RTL direction differs')
    need(proof.get('fixtureManifestSHA256') == digest(local_file(root, 'fixture-manifest.json')),
         'Native fixture read does not match the actual imported bytes')
    need(proof.get('initialInventory') == library.get('assets'), 'Native initial PhotoKit observations disagree')
    need(v4.library_by_id(library) and len(library['assets']) == 37, 'Exact initial native inventory required')
    sample = v4.legacy.audit_sample_media(library, fixture)
    need(sample['status'] == 'PASS', 'Actual PhotoKit inventory differs from the approved filename/type fixture: ' + '; '.join(sample['errors']))
    observations = v4.load_evidence(root)
    need(type(observations) is list and len(observations) >= 6, 'Real native read-only observation sequence missing')
    # Physical decisions remain LTR even inside an RTL app. Bind exact action-
    # specific events, one new decision row and genuine post-release PNG/AX.
    held_results = [validate_held_commit(root, observations, basename, direction, row['language'])
                    for basename, direction in (('concept-a-l10n-swipe', 'left'),
                                                ('concept-a-l10n-later-swipe', 'right'))]
    initial = observed_state(observations, 'l10n-initial-library')
    need(type(initial) is dict and initial.get('inventory') == library['assets']
         and initial.get('locale') == row['apple_locale'] and initial.get('layoutDirection') == proof['initialDirection']
         and initial.get('fixtureMode') is False and initial.get('reduceTransparency') is True
         and initial.get('setupErrors') == [],
         'Initial PhotoKit and app-language state must bind the actual ordered native readback')
    need(proof.get('logo') == initial.get('logo'), 'Native branding component metadata changed')
    decisions = observed_state(observations, 'l10n-real-decisions')
    need(type(decisions) is dict and len(decisions.get('basketIDs', [])) == 2, 'Two real UI Trash decisions required')
    actual_ids = {item['filename']: item['id'] for item in library['assets']}
    need(set(decisions['basketIDs']) == {actual_ids['CA_30_pretty_23.jpg'], actual_ids['CA_30_pretty_24.jpg']},
         'Physical left swipe must Trash only the two real neutral originals')
    later = next((item for item in decisions.get('decisions', []) if item.get('id') == actual_ids['CA_30_pretty_06.jpg']), {})
    need(later.get('disposition') == 'later', 'Physical right swipe must remain Later even in RTL')
    scan = observed_state(observations, 'duplicate-scan-finished')
    need(type(scan) is dict and scan.get('duplicates', {}).get('complete') is True
         and scan['duplicates'].get('failed') is False and len(scan['duplicates'].get('groups', [])) == 1,
         'One real complete two-image duplicate scan required')
    group = scan['duplicates']['groups'][0]
    need(set(group.get('assetIDs', [])) == {actual_ids['CA_10_duplicate_a.jpg'], actual_ids['CA_11_duplicate_b.jpg']},
         'No injected duplicate group may replace the real hash-identical pair')
    measured = observed_state(observations, 'large-files-measured')
    large_ids = {actual_ids['CA_40_large_01.mp4'], actual_ids['CA_40_large_02.mp4']}
    large_rows = measured.get('largeFiles', []) if type(measured) is dict else []
    need(large_ids.issubset({item.get('id') for item in large_rows
                             if item.get('isVideo') is True and type(item.get('bytes')) is int
                             and item['bytes'] > 100_000_000}),
         'Two real native measured >100 MB large videos required')
    series = observed_state(observations, 'l10n-real-series')
    series_ids = {actual_ids[f'CA_20_series_{i:02}.jpg'] for i in range(1, 7)}
    need(type(series) is dict and any(set(ids) == series_ids for ids in series.get('series', [])),
         'Actual six-photo native series grouping required')
    collage = observed_state(observations, 'collage-four-originals-loaded')
    collage_rows = collage.get('collageSources', {}) if type(collage) is dict else {}
    native_collage_ids = {actual_ids[f'CA_30_pretty_{i:02}.jpg'] for i in range(1, 5)}
    need(set(collage_rows.get('projectIDs', [])) == native_collage_ids and
         native_collage_ids.issubset(set(collage_rows.get('loadedIDs', []))) and
         collage_rows.get('missingIDs') == [], 'Actual rendered four-stock-photo collage required')
    return {'status': 'PASS', 'initial_inventory_sha256': digest(local_file(root, 'concept-a-library.json')),
            'native_observation_sha256': digest(local_file(root, 'concept-a-evidence.json')),
            'library_proof_sha256': digest(local_file(root, 'localized-library-proof.json')),
            'photo_count': 35, 'video_count': 2, 'real_trash_decisions': 2, 'real_later_decisions': 1,
            'actual_duplicate_groups': 1, 'held_gesture_readbacks': held_results}


def validate_screens(root, row, receipts):
    by_file = {}
    for item in receipts:
        name = item.get('file')
        need(type(name) is str and name not in by_file, 'Duplicate native screenshot receipt')
        need(item.get('language') == row['language'], 'UI test receipt used another language')
        by_file[name] = item
    names = three_b.screens(row['language'])
    expected = {name + '.png' for name in names}
    need(expected <= set(by_file), 'Native capture receipts omit an approved r5 slot/detail source')
    actual = []
    for name in names:
        relative = f'screenshots/{name}.png'
        need(name + '.png' in by_file, 'Missing own-locale actual capture receipt: ' + name)
        path = local_file(root, relative)
        with Image.open(path) as image:
            image.load()
            need(image.size == (1206, 2622) and image.mode in ('RGB', 'RGBA') and
                 image.convert('RGBA').getchannel('A').getextrema() == (255, 255),
                 'Genuine opaque full-size iPhone screen required: ' + relative)
            actual.append({'file': relative, 'sha256': digest(path), 'bytes': path.stat().st_size,
                           'width': image.width, 'height': image.height, 'mode': image.mode})
    three_b.duplicate_sources(actual, row['language'])
    held = load(root, 'stills/concept-a-l10n-swipe.json')
    need(held.get('name') == 'concept-a-l10n-swipe' and type(held.get('returncode')) is int
         and held['returncode'] == 0 and type(held.get('requested')) in (int, float)
         and type(held.get('finished')) in (int, float) and 0 < held['requested'] < held['finished'],
         'Real simctl still acquisition during the held left swipe required')
    need(digest(local_file(root, 'screenshots/concept-a-l10n-swipe.png')) == actual[0]['sha256'],
         'Swipe screenshot must be an exact copy of the actual while-held simctl PNG (screenshots/, not stills/)')
    logo_path = local_file(root, 'branding/native-wordmark.png')
    need(digest(logo_path) == digest(local_file(root, 'screenshots/concept-a-logo.png')),
         'Original native component export differs from captured app-owned wordmark')
    logo_meta = load(root, 'branding/native-wordmark.json')
    with Image.open(logo_path) as image:
        image.load()
        need(image.mode == 'RGBA' and image.width > 0 and image.height > 0
             and image.getchannel('A').getextrema()[0] < 255, 'Original transparent native wordmark required')
        need((logo_meta.get('width'), logo_meta.get('height')) == image.size and
             (logo_meta.get('component'), logo_meta.get('dialComponent')) == ('VaultDialWordmark', 'CombinationDial'),
             'Wordmark must be the native app-owned dial/Q component')
    return actual, {'file': 'branding/native-wordmark.png', 'sha256': digest(logo_path),
                    'metadata_sha256': digest(local_file(root, 'branding/native-wordmark.json'))}


def validate_states(root, row, screens):
    """The r5 source set is not satisfied by twelve arbitrary, correctly named PNGs."""
    by_name = {item['file']: item['sha256'] for item in screens}
    log = v4.load_evidence(root)
    def state(checkpoint):
        index, value = v4.checkpoint(log, checkpoint)
        v4.observed_snapshot(log, value, minimum=index, label=checkpoint)
        return value
    ordered = [v4.checkpoint(log, checkpoint)[0] for checkpoint in
               ('l10n-initial-library', 'l10n-real-decisions',
                'l10n-vault-five-originals-moved', 'l10n-months-tour-dismissed',
                'l10n-trash-measured')]
    need(ordered == sorted(set(ordered)), 'Native r5 decisions/vault/month/trash checkpoints are out of order')
    initial = state('l10n-initial-library')
    items = {item['filename']: item['id'] for item in initial['inventory']}
    decided = state('l10n-real-decisions')
    expected_trash = {items['CA_30_pretty_23.jpg'], items['CA_30_pretty_24.jpg']}
    need(set(decided.get('basketIDs', [])) == expected_trash,
         'Approved trash scene requires two real neutral photos selected through native swipes')
    trash = state('l10n-trash-measured')
    need(set(trash.get('basketIDs', [])) == expected_trash,
         'Trash source must retain both actual decisions before the iOS confirmation')
    need(trash.get('reduceTransparency') is True and
         expected_trash <= {item.get('id') for item in trash.get('measurements', [])
                            if item.get('state') == 'known'},
         'Trash native source requires real measured items and public transparency setting')
    vault = state('l10n-vault-five-originals-moved')
    media = vault.get('vault', {})
    originals = {items[f'CA_30_pretty_{n:02}.jpg'] for n in range(1, 6)}
    rows = media.get('items', [])
    need(media.get('unlocked') is True and media.get('importing') is False
         and media.get('stillInPhotos') == 0 and type(rows) is list and len(rows) == 5
         and {item.get('originalID') for item in rows} == originals
         and all(item.get('thumbnailReady') is True and type(item.get('measuredBytes')) is int
                 and item['measuredBytes'] > 0 for item in rows)
         and originals.isdisjoint({item.get('id') for item in vault.get('inventory', [])}),
         'Approved vault scene requires five actually imported, loaded private photos and removed originals')
    vault_tree = local_file(root, 'screenshots/concept-a-vault.txt').read_text(encoding='utf-8')
    need(vault_tree.count('vault.media.item.') >= 5 and 'vault_still_in_photos_action' not in vault_tree,
         'Filled vault native screenshot AX must show five media cells and no Photos warning')
    vault_receipt = load(root, 'localized-vault-proof.json')
    need(vault_receipt.get('schema') == 1 and vault_receipt.get('status') == 'PASS'
         and vault_receipt.get('source') == 'screenshots/concept-a-vault.png'
         and vault_receipt.get('vault') == media
         and set(vault_receipt.get('originalIDs', [])) == originals
         and vault_receipt.get('sourceFiles') == [f'CA_30_pretty_{n:02}.jpg' for n in range(1, 6)]
         and type(vault_receipt.get('nativeDeleteLabel')) is str and vault_receipt['nativeDeleteLabel'].strip(),
         'Filled vault source must bind its real import/deletion receipt to native observation')
    native_vault = validate_native_dialog(root, vault_receipt.get('nativeDialog'), 5, 'localized-vault-system-alert')
    native_buttons = native_vault['buttonLabels']
    shipped_delete = json.loads((concept_a_locales.ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']['edit_mk_delete']['localizations'][row['language']]['stringUnit']['value']
    english_pair = set(native_buttons) == {'Delete', 'Don’t Allow'}
    affirmative = 'Delete' if english_pair else shipped_delete
    need(native_buttons.count(affirmative) == 1 and vault_receipt['nativeDeleteLabel'] == affirmative
         and vault_receipt.get('nativeCancelLabel') == next(b for b in native_buttons if b != affirmative)
         and vault_receipt.get('nativeAlertLabels') == [native_vault['title']] + native_buttons
         and vault_receipt.get('nativeDeleteSelectionMethod') == (
             'observed native English Delete/Don’t Allow pair; language NOT RUN' if english_pair else
             'exact shipped standalone Delete and distinct observed native nonselected action'),
         'Vault must bind the actually observed native Delete/other pair, not app Cancel or an index')

    held = load(root, 'stills/concept-a-l10n-later-swipe.json')
    initial_held = load(root, 'stills/concept-a-l10n-swipe.json')
    notification_preflights = [validate_notification_preflight(root, basename, before) for basename, before in (
        ('localized-before-held-swipe', initial_held['requested']),
        ('localized-before-later-swipe', held['requested']))]
    proof = load(root, 'stills/concept-a-l10n-later-swipe-after-release.json')
    frames, chosen = proof.get('frames'), proof.get('selectedFrameIndex')
    need(held.get('name') == 'concept-a-l10n-later-swipe' and held.get('returncode') == 0
         and type(held.get('requested')) in (float, int)
         and type(held.get('finished')) in (float, int) and 0 < held['requested'] < held['finished']
         and proof.get('method') == 'six-second actual native screenshot burst, then offline Vision before AX reads'
         and proof.get('ocrAfterAllCaptures') is True and proof.get('realTransientLifetimeUnchanged') is True
         and proof.get('actualDateAndChangeVisible') is True
         and type(frames) is list and len(frames) >= 2 and type(chosen) is int
         and 0 <= chosen < len(frames), 'Post-right-swipe pill must have actual timed native burst and selected frame')
    need(all(type(frame) is dict and frame.get('index') == index and
             type(frame.get('captureStarted')) in (int, float) and
             type(frame.get('captureFinished')) in (int, float) and
             proof['acquisitionStarted'] <= frame['captureStarted'] <= frame['captureFinished'] <= proof['acquisitionFinished']
             for index, frame in enumerate(frames)), 'Actual ordered pre-OCR frame capture timestamps required')
    selected = frames[chosen]
    need(selected.get('ocrPerformed') is True and selected.get('actualDateAndChangeVisible') is True
         and selected.get('dateAndActionVisibleBeforeNotificationCheck') is True
         and selected.get('knownNotificationDetected') is False
         and selected.get('notificationCheck') == 'immutable OCR rejects Apple Intelligence; independent source VQA still required'
         and type(selected.get('recognizedText')) is str and selected['recognizedText'].strip()
         and not known_notification_present(selected['recognizedText'])
         and proof['analysisStarted'] >= proof['acquisitionFinished']
         and selected['captureStarted'] == proof.get('captureStarted')
         and selected['captureFinished'] == proof.get('captureFinished'),
         'Selected frame must show the actual localized date and Change, with OCR after acquisition')
    pill_frame = f'stills/concept-a-l10n-later-swipe-after-release-frame-{chosen}.png'
    need(digest(local_file(root, pill_frame)) == by_name['screenshots/concept-a-later.png'],
         'Approved Later source must be the selected post-release pill frame, not the Later list or active drag')
    changed = json.loads((concept_a_locales.ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']['change']['localizations'][row['language']]['stringUnit']['value']
    need(pill_action_matches(selected['recognizedText'], changed, row['language'])
         and selected.get('expectedChange') == changed
         and selected.get('actionComparison') == ('German OCR action only: case/diacritic insensitive' if row['language'] == 'de'
                                                 else 'case insensitive exact localized action')
         and type(selected.get('expectedDate')) is str and selected['expectedDate']
         and selected['expectedDate'].casefold() in selected['recognizedText'].casefold(),
         'Actual selected native pill OCR must contain the localized Change action')

    month = audit_localized_months(root, screens, load(root, 'concept-a-library.json'))
    need(month.get('status') == 'PASS' and month.get('completed_month') == '2026-10'
         and month.get('partial_month') == '2026-11' and month.get('untouched_month') == '2026-09',
         'Approved monthly source must show full completed/partial/untouched real cells')
    month['schema_validation'] = 'TEST09_REUSES_STRICT_ACTUAL_V4_MONTH_SCHEMA_1'
    smart = load(root, 'smart-review-proof.json')
    smart_file = 'screenshots/concept-a-v4-smart-review.png'
    validate_similar_scene(smart)
    smart_tree = local_file(root, 'screenshots/concept-a-v4-smart-review.txt').read_text(encoding='utf-8')
    need(any('Button' in line and smart['resultsButton'] in line for line in smart_tree.splitlines()),
         'Actual native Smart Review result button must appear in saved source AX')
    if row['language'] == 'en':
        dialog = load(root, 'localized-system-dialog.json')
        bounds = v4.rect(dialog.get('nativeRect'), 'actual system-dialog native rect')
        native_final = validate_native_dialog(root, dialog.get('nativeDialog'), 2, 'localized-final-system-alert')
        need(dialog.get('nativeButtonsUntouched') is True and set(dialog.get('trashAssetIDs', [])) == expected_trash
             and dialog.get('systemAlertLabel') == native_final['title']
             and dialog.get('systemButtonLabels') == native_final['buttonLabels']
             and local_file(root, 'screenshots/concept-a-delete-confirm-system.txt').read_bytes() ==
                 local_file(root, 'localized-final-system-alert.txt').read_bytes(),
             'Final two-photo native confirmation must be capture-only and bind exact neutral originals')
        need(dialog.get('source') == 'screenshots/concept-a-delete-confirm.png'
             and type(dialog.get('consecutiveStableSamples')) is int
             and dialog['consecutiveStableSamples'] >= 3
             and v4.contains((0, 0, 1206, 2622), bounds)
             and digest(local_file(root, 'stills/concept-a-l10n-delete-confirm-before.png'))
                 == by_name['screenshots/concept-a-delete-confirm.png'],
             'Approved delete source must be the unchanged, stabilized real iOS dialog frame')
    else:
        captured = state('l10n-trash-3b-captured')
        need(captured.get('basketIDs') == trash.get('basketIDs') and captured.get('decisions') == trash.get('decisions'),
             '3b capture must preserve the same actual Trash/ledger state without confirmation input')
    games = load(root, 'concept-a-games-round.json')
    need(games.get('cardCount') == 24 and type(games.get('matchedCardIDs')) is list
         and len(set(games['matchedCardIDs'])) >= 6 and games.get('finished') is False
         and games.get('source') == 'actual library-photo round through native taps',
         'Approved Games source must be a genuine unfinished, filled photo Pairs round')
    return {'status': 'PASS', 'source_state': 'approved-r5-twelve-distinct-native-scenes',
            'filled_vault_items': 5, 'trash_items': 2, 'later_selected_frame': chosen,
            'later_burst_sha256': digest(local_file(root, 'stills/concept-a-l10n-later-swipe-after-release.json')),
            'later_frame_sha256': by_name['screenshots/concept-a-later.png'],
            'notification_preflights': notification_preflights,
            'vault_proof_sha256': digest(local_file(root, 'localized-vault-proof.json')),
            'month_progress': month, 'smart_review_sha256': digest(local_file(root, 'smart-review-proof.json')),
            'dialog_receipt_sha256': digest(local_file(root, 'localized-system-dialog.json')) if row['language'] == 'en' else None,
            'games_round_sha256': digest(local_file(root, 'concept-a-games-round.json'))}


def validate_ui(root, row, screens):
    names = three_b.screens(row['language'])
    keys = tuple('basket_empty_media' if row['language'] != 'en' and key == 'basket_confirm_media_action' else key for key in KEYS)
    proof = load(root, 'localized-ui-proof.json')
    need(proof.get('schema') == 1 and proof.get('storeLocale') == row['store_locale']
         and proof.get('language') == row['language'] and proof.get('appleLocale') == row['apple_locale'],
         'UI proof locale/region does not bind this Store job')
    need(type(proof.get('nativeSources')) is list and len(proof['nativeSources']) == len(SCREENS)
         and set(proof['nativeSources']) == {screen['file'] for screen in screens},
         'Native test09 must enumerate the exact 12 approved r5 sources, including inset sources')
    need(proof.get('heldSwipeDirection') == 'left'
         and proof.get('rtlIllustrativeGestureUndone') is False,
         'Physical left=Trash/right=Later must not reverse in the RTL feed')
    catalog = json.loads((concept_a_locales.ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings']
    anchors = proof.get('anchors')
    need(type(anchors) is list and len(anchors) >= len(SCREENS),
         'Every approved native source needs a real UI/action proof anchor')
    need({item.get('file') for item in anchors} == {item['file'] for item in screens}
         and len({(item.get('file'), item.get('key')) for item in anchors}) == len(anchors),
         'Native anchor set must equal the r5 sources with unique observed semantic keys')
    changed = 0
    for name, key in zip(names, keys):
        a = next((item for item in anchors if item['file'] == f'screenshots/{name}.png' and item.get('key') == key), None)
        need(a is not None, name + ': required source semantic/AX key missing')
        need(a.get('key') == key, name + ': expected screen semantic/key changed')
        string = catalog.get(key, {}).get('localizations', {}).get(row['language'], {}).get('stringUnit', {}).get('value')
        english = catalog.get(key, {}).get('localizations', {}).get('en', {}).get('stringUnit', {}).get('value')
        if key in ('basket_confirm_media_action', 'basket_empty_media'):
            need(type(a.get('localizedText')) is str and a['localizedText'] and a['localizedText'] == a.get('actualLabel'),
                 'Real formatted native Trash/action label required')
            need('%' not in a['localizedText'] and a['localizedText'] != key,
                 'Do not accept untranslated or unformatted native quantity')
        else:
            need(type(string) is str and string and string != key, 'Shipped UI catalog key absent: ' + key)
            need(a.get('localizedText') == string and
                 string in (a.get('actualLabel', '') + ' ' + a.get('actualValue', '')),
                 name + ': actual localized AX label/value differs from the shipped xcstrings language')
        if key != 'basket_confirm_media_action':
            ax_file = f'screenshots/{name}.txt'
            if name == 'concept-a-games':
                need(a.get('nativeProofFile') == 'concept-a-games-round.json',
                     'Game anchor must bind actual matched photo-card proof rather than invented AX value')
                game = load(root, a['nativeProofFile'])
                validate_game_card_readback(root, game, string)
                if string != english:
                    changed += 1
                continue
            if a.get('nativeAXFile') is not None:
                need(a['nativeAXFile'] == ax_file and type(a.get('actualRole')) is str
                     and a['actualRole'] in ('Button', 'StaticText', 'NavigationBar', 'Cell', 'Other'),
                     'Saved native anchor must name its observed AX role and exact source tree')
            tree = local_file(root, ax_file).read_text(encoding='utf-8')
            def observed_line(line):
                role = a.get('actualRole') if a.get('nativeAXFile') else None
                if not re.search(r'\b' + (re.escape(role) if role else r'(?:Button|StaticText|NavigationBar|Cell|Other)') + r'\b', line):
                    return False
                # XCTest's saved debugDescription uses single-quoted labels,
                # often an unquoted value, and a point-frame. An identifier
                # containing the expected string is NOT a visible AX label.
                text_field = r"(?:'((?:\\.|[^'\\])*)'|\"((?:\\.|[^\"\\])*)\")"
                label = re.search(r'\blabel:\s*' + text_field, line)
                value = re.search(r'\bvalue:\s*' + text_field, line)
                def decoded(match):
                    if not match:
                        return ''
                    return ast.literal_eval("'" + match.group(1) + "'") if match.group(1) is not None else json.loads('"' + match.group(2) + '"')
                decoded_label = decoded(label)
                decoded_value = decoded(value)
                if not value:
                    plain = re.search(r'\bvalue:\s*([^,]+)', line)
                    decoded_value = plain.group(1).strip() if plain else ''
                frame = re.search(r'\{\{\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*\},\s*\{\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\}\}', line)
                if not frame:
                    return False
                x, y, width, height = map(float, frame.groups())
                if not (width > 0 and height > 0 and x >= -0.5 and y >= -0.5
                        and x + width <= 402.5 and y + height <= 874.5):
                    return False
                return (type(a.get('actualLabel')) is str and type(a.get('actualValue')) is str
                        and bool((a['actualLabel'] + a['actualValue']).strip())
                        and a['actualLabel'] == decoded_label and
                        (a['actualValue'] == decoded_value or a['actualValue'] == '' and not decoded_value)
                        and ((string if string is not None else a['localizedText']) in decoded_label
                             or (string if string is not None else a['localizedText']) in decoded_value))
            need(any(observed_line(line) for line in tree.splitlines()),
                 name + ': saved native AX role and complete observed label/value required; expected text is not evidence')
        if string is not None and string != english:
            changed += 1
    extra = [item for item in anchors if item.get('key') not in KEYS]
    need(len(extra) <= 1 and all(item.get('file') == 'screenshots/concept-a-v4-smart-review.png'
                                  and item.get('key') == 'ana_similar'
                                  and item.get('localizedText') == catalog[item['key']]['localizations'][row['language']]['stringUnit']['value']
                                  for item in extra),
         'Only the actual localized Smart Review kind may add a second semantic anchor')
    for item in extra:
        need(item.get('nativeAXFile') == 'screenshots/concept-a-v4-smart-review.txt'
             and item.get('actualRole') in ('Button', 'StaticText', 'NavigationBar', 'Cell', 'Other')
             and type(item.get('actualLabel')) is str and type(item.get('actualValue')) is str,
             'Smart Review kind must be a real saved native AX anchor')
        lines = local_file(root, item['nativeAXFile']).read_text(encoding='utf-8').splitlines()
        need(any(item['actualRole'] in line and
                 (re.search(r"\blabel:\s*'" + re.escape(item['actualLabel']) + "'", line)
                  or re.search(r'\blabel:\s*"' + re.escape(item['actualLabel']) + r'"', line))
                 for line in lines), 'Actual Smart Review kind label must exist on its saved native AX role')
    need(row['language'] == 'en' or changed >= 3, 'Only English UI anchors were observed for a non-English Store locale')
    if row['language'] == 'en':
        dialog = load(root, 'localized-system-dialog.json')
        confirmation = next(item for item in anchors if item['file'] == 'screenshots/concept-a-delete-confirm.png')
        need(dialog.get('schema') == 1 and dialog.get('actualAppConfirmation') == confirmation['localizedText']
             and type(dialog.get('systemButtonLabels')) is list and len(dialog['systemButtonLabels']) >= 2
             and all(type(label) is str and bool(label.strip()) for label in dialog['systemButtonLabels'])
             and type(dialog.get('systemAlertLabel')) is str and bool(dialog['systemAlertLabel'].strip()),
             'Actual SpringBoard alert labels and native action context required')
        system_ax = local_file(root, 'screenshots/concept-a-delete-confirm-system.txt').read_text(encoding='utf-8')
        need(all(any('Button' in line and label in line for line in system_ax.splitlines())
                     for label in dialog['systemButtonLabels']),
             'Actual saved SpringBoard alert AX must contain both observed system buttons')
        need(dialog.get('languageGate', '').startswith('NOT RUN') and proof.get('systemDialogLanguage', '').startswith('NOT RUN'),
             'System alert language may not be falsely marked verified')
    else:
        need(proof.get('systemDialogLanguage') == 'NOT APPLICABLE; variant 3b does not open the final confirmation',
             'Non-English native UI proof must explicitly exclude final system-dialog pixels')
    game = load(root, 'concept-a-games-round.json')
    game_anchor = next(item for item in anchors if item['file'] == 'screenshots/concept-a-games.png')
    need(game.get('matchedPrefix') == game_anchor['localizedText']
         and len(game.get('matchedCardIDs', [])) >= 6
         and all(value.startswith(game['matchedPrefix']) for value in game.get('matchedValues', [])),
         'Actual localized matched photo-card readback required')
    return {'status': 'PASS', 'native_ui_anchors': len(SCREENS), 'non_english_keys': changed,
            'ui_proof_sha256': digest(local_file(root, 'localized-ui-proof.json')),
            'system_dialog_sha256': digest(local_file(root, 'localized-system-dialog.json')) if row['language'] == 'en' else None,
            'system_dialog_language_visual': 'NOT RUN'}


def collect(root, sources, allowlist, fixture_root, locale):
    root = Path(root).resolve()
    need(root.is_dir() and concept_a_locales.ROOT not in root.parents and root != concept_a_locales.ROOT,
         'Evidence must remain outside repository')
    row = concept_a_locales.resolve(locale)
    gates, errors = {}, []
    def gate(label, function):
        try:
            result = function()
            if label == 'fixture':
                gates[label] = result[1]
            elif label == 'native_xctest':
                gates[label] = {**result[0], 'capture_receipts_sha256': result[2]}
            elif label == 'source_pixels':
                gates[label] = {'status': 'PASS', 'native_screen_count': len(result[0]),
                                'sha256_by_file': {screen['file']: screen['sha256'] for screen in result[0]},
                                'native_wordmark_sha256': result[1]['sha256']}
            else:
                gates[label] = result
            return result
        except Exception as error:
            errors.append(f'{label}: {type(error).__name__}: {error}')
            gates[label] = {'status': 'FAIL', 'error': str(error)}
            return None
    pins = gate('run_pins', lambda: validate_pins(root, row))
    design = gate('approved_r5_source_set', approved_sources)
    gate('native_settings', lambda: validate_settings(root, row))
    gate('editor_rail', lambda: editor_rail.audit(root, row, v4.load_evidence(root)))
    gate('image3_variant', lambda: three_b.validate(root, row, json.loads((concept_a_locales.ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))['strings'])
         if row['language'] != 'en' else {'status': 'PASS', 'variant': three_b.variant('en'), 'visual_qa': 'NOT RUN'})
    manifest = gate('fixture', lambda: validate_fixture(root, sources, allowlist, fixture_root))
    test = gate('native_xctest', lambda: validate_test(root))
    fixture = manifest[0] if manifest else None
    if fixture:
        gate('actual_photokit', lambda: validate_library(root, fixture, row))
    else:
        gates['actual_photokit'] = {'status': 'FAIL', 'error': 'Prerequisite fixture absent'}
        errors.append('actual_photokit: prerequisite fixture absent')
    if test and design:
        files = gate('source_pixels', lambda: validate_screens(root, row, test[1]))
    else:
        files = None
        gates['source_pixels'] = {'status': 'FAIL', 'error': 'Prerequisite native test or approved r5 master absent'}
        errors.append('source_pixels: prerequisite native test or approved r5 master absent')
    if files:
        gate('approved_scene_states', lambda: validate_states(root, row, files[0]))
        gate('ui_localization', lambda: validate_ui(root, row, files[0]))
    else:
        gates['approved_scene_states'] = {'status': 'FAIL', 'error': 'Prerequisite native sources absent'}
        errors.append('approved_scene_states: prerequisite native sources absent')
        gates['ui_localization'] = {'status': 'FAIL', 'error': 'Prerequisite native sources absent'}
        errors.append('ui_localization: prerequisite native sources absent')
    runtemp = os.environ.get('RUNNER_TEMP')
    def app_identity():
        plist = Path(runtemp or '_absent_') / 'store-build/Build/Products/Debug-iphonesimulator/PhotoMaid.app/Info.plist'
        with plist.open('rb') as stream:
            info = plistlib.load(stream)
        need(info.get('CFBundleDisplayName') == 'GaleriQ' and info.get('CFBundleShortVersionString') == '1.0.1'
             and info.get('CFBundleIdentifier') == 'com.mrdevn4ever.photomaid', 'Actual built app identity mismatch')
        device = load(root, 'device.json')
        requested = os.environ.get('CAPTURE_IOS_RUNTIME')
        need(requested in ('26.4', '26.5'), 'Explicit localized QA runtime pin required')
        need(device.get('name') == 'iPhone 17 Pro' and device.get('device_class') == 'iphone-medium'
             and device.get('runtime_requested') == requested
             and device.get('runtime') == 'com.apple.CoreSimulator.SimRuntime.iOS-' + requested.replace('.', '-')
             and re.fullmatch(re.escape(requested) + r'(?:\.\d+)?', device.get('os_version', '')),
             'Wrong native simulator/model/runtime')
        os_languages = local_file(root, 'simulator-languages.txt')
        os_region = local_file(root, 'simulator-region.txt')
        need(concept_a_locales.primary_apple_language(os_languages.read_text(encoding='utf-8')) == row['language']
             and os_region.read_text(encoding='utf-8').strip() == row['apple_locale'],
             'Actual rebooted simulator-global AppleLanguages/AppleLocale readback differs from app launch pins')
        return {'status': 'PASS', 'app': {k: info.get(k) for k in ('CFBundleDisplayName', 'CFBundleShortVersionString', 'CFBundleVersion', 'CFBundleIdentifier')},
                'device': device, 'device_sha256': digest(local_file(root, 'device.json')),
                'simulator_languages_sha256': digest(os_languages), 'simulator_region_sha256': digest(os_region),
                'xcode_sha256': digest(local_file(root, 'xcode.txt')),
                'status_bar_command_sha256': digest(local_file(root, 'status-bar.txt'))}
    gate('app_and_device', app_identity)
    bound_screens = [{**screen, 'run_id': pins['run_id'], 'run_attempt': pins['run_attempt'],
                      'capture_commit': pins['commit'], 'capture_language': row['language']}
                     for screen in files[0]] if files and pins else []
    report = {'schema_version': 3, 'status': 'FAIL' if errors else 'PASS',
              'native_source_status': 'FAIL' if errors else 'PASS',
              'store_readiness_status': 'NOT RUN; marketing copy, system-dialog visual QA, exports and exact-attempt API completion remain independent',
              'scene': three_b.SCENE, 'locale': row, 'image3_variant': three_b.variant(row['language']),
              'approved_r5_source_master': design,
              'run': pins, 'fixture': manifest[1] if manifest else None,
              'native_xctest': test[0] if test else None,
              'capture_receipts_sha256': test[2] if test else None,
              'screens': bound_screens,
              'source_pixels_sha256': {screen['file']: screen['sha256'] for screen in bound_screens},
              'native_dial_logo': files[1] if files else None,
              'gates': gates, 'native_dialog_language_and_appearance': ('NOT RUN; inspect actual English system-alert pixels/AX' if row['language'] == 'en' else 'NOT APPLICABLE; 3b contains no final app/iOS dialog'),
              'visual_qa': 'NOT RUN', 'store_exports': 'NOT RUN',
              'exact_attempt_api_completion': 'NOT RUN; only post-run GET /actions/runs/ID/attempts/N + complete jobs can establish this',
              'captured_at': dt.datetime.now(dt.timezone.utc).isoformat(), 'errors': errors}
    (root / 'capture_provenance.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--sources', type=Path, required=True)
    parser.add_argument('--allowlist', type=Path, required=True)
    parser.add_argument('--fixture-root', type=Path, required=True)
    parser.add_argument('--locale', required=True)
    args = parser.parse_args(argv)
    try:
        result = collect(args.root, args.sources, args.allowlist, args.fixture_root, args.locale)
    except Exception as error:
        print(json.dumps({'status': 'FAIL', 'error': f'{type(error).__name__}: {error}'}))
        return 1
    print(json.dumps({'status': result['status'], 'locale': args.locale, 'native_screens': len(result['screens']),
                      'exact_attempt_api_completion': result['exact_attempt_api_completion'], 'errors': result['errors']},
                     ensure_ascii=False))
    return 0 if result['status'] == 'PASS' else 1

if __name__ == '__main__':
    raise SystemExit(main())
