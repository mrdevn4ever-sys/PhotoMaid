#!/usr/bin/env python3
"""Closed variant-3b native source contract; never renders or edits UI pixels.

An enlarged detail is the SAME immutable native Trash snapshot, not a new UI
state. Only this declared same-state pair may share PNG/AX bytes. English keeps
the r5 PhotoKit-dialog source. Native/visual/export acceptance stay separate.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata

EN_STORES = frozenset(('en-US', 'en-GB', 'en-AU', 'en-CA'))
LEGACY_SCREENS = ('concept-a-swipe', 'concept-a-large-files', 'concept-a-duplicates',
                  'concept-a-trash', 'concept-a-delete-confirm', 'concept-a-vault',
                  'concept-a-later', 'concept-a-v4-months', 'concept-a-v4-smart-review',
                  'concept-a-collage', 'concept-a-editor', 'concept-a-games')
SCENE = 'concept-a-r5-3b-localized-twelve-native-ui-sources'
PHONE = (180, 700, 1140, 2787)
SYSTEM_ENGLISH = re.compile(r'allow\s*[“\"\']?galeriq|don[’\']?t\s+allow|delete\s+\d+\s+photos?|allow.{0,70}to\s+delete', re.I)
FORBIDDEN = re.compile(r'free|gr[aá]tis|kostenlos|kostenfrei|\bfrei\b|gratuit|\blibre\b|\blivre\b|photomaid|[$€£¥]', re.I)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def variant(language):
    return 'r5-english-ios-dialog' if language == 'en' else '3b-native-app-trash-no-dialog'


def text_size_policy(language):
    """Actual supported simulator setting and public UIKit category, not UI edits."""
    if language == 'en':
        return 'large', 'UICTContentSizeCategoryL'
    if language == 'de':
        # Smoke 3: genuine medium German footer is clipped by the bottom bar.
        return 'extra-small', 'UICTContentSizeCategoryXS'
    return 'medium', 'UICTContentSizeCategoryM'


def screens(language):
    return tuple('concept-a-trash-detail' if language != 'en' and n == 'concept-a-delete-confirm' else n
                 for n in LEGACY_SCREENS)


def text_size_readback(language):
    """Exact retained simctl wire spelling, distinct from its command input."""
    return 'extra-Small' if language == 'de' else text_size_policy(language)[0]


def duplicate_sources(records, language):
    groups = {}
    for row in records:
        groups.setdefault(row['sha256'], set()).add(row['file'])
    repeated = [names for names in groups.values() if len(names) > 1]
    allowed = {'screenshots/concept-a-trash.png', 'screenshots/concept-a-trash-detail.png'}
    need(not repeated if language == 'en' else repeated == [allowed],
         'Only the exact same-state 3b Trash/full-detail pair may share native bytes')


def quoted(line, field):
    found = re.search(r'\b' + re.escape(field) + r''':\s*(['"])((?:\\.|(?!\1).)*)\1''', line)
    return re.sub(r'\\(.)', r'\1', found[2]) if found else None


def frame_from_line(line):
    found = re.search(r'\{\{\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*\},\s*\{\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\}\}', line)
    need(found is not None, 'Actual saved native Trash AX frame absent')
    return dict(zip(('x', 'y', 'width', 'height'), map(float, found.groups())))


def count_format_matches(actual, template, count=2):
    need(type(actual) is str and type(template) is str and template, 'Actual native Trash text required')
    pieces = re.split(r'%(?:[1-9][0-9]*\$)?(?:lld|ld|d|i)', template)
    if len(pieces) == 1:
        return actual == template
    if len(pieces) != 2:
        return False
    found = re.fullmatch(re.escape(pieces[0]) + r'(\d+)' + re.escape(pieces[1]), actual)
    return bool(found) and int(''.join(str(unicodedata.decimal(c)) for c in found[1])) == count


def templates(catalog, language):
    # Exact count-two plural category used by the app's PluralRules.
    lang = language.split('-')[0]
    category = ('two' if lang in ('ar', 'he', 'sl') else
                'few' if lang in ('cs', 'sk', 'hr', 'bs', 'sr', 'ro', 'ru', 'uk', 'pl') else 'other')
    def text(key):
        return catalog.get(key, {}).get('localizations', {}).get(language, {}).get('stringUnit', {}).get('value')
    remove = text('basket_empty_media#' + category) or text('basket_empty_media#other')
    values = {'basket': text('basket'), 'basket_count': text('basket_count'),
              'basket_intro': text('basket_intro'), 'basket_empty_media': remove}
    need(all(type(v) is str and v and v != k for k, v in values.items()), 'Shipped native 3b text missing')
    return values


def detail_specs(anchors):
    """Crop native full-width bands from actual text/Button frames, no upscale."""
    records = {a['key']: a for a in anchors}
    texts = [records[key]['frame'] for key in ('basket', 'basket_count', 'basket_intro')]
    header = [0, math.floor(min(f['y'] for f in texts) * 3) - 18, 1206,
              math.ceil(max(f['y'] + f['height'] for f in texts) * 3) + 18]
    f = records['basket_empty_media']['frame']
    button = [0, math.floor(f['y'] * 3) - 18, 1206, math.ceil((f['y'] + f['height']) * 3) + 18]
    need(0 <= header[1] < header[3] < button[1] < button[3] <= 2622,
         'Genuine whole Trash header and remove button must fit in the native viewport')
    width = 1080
    hh = round((header[3] - header[1]) * width / 1206)
    bh = round((button[3] - button[1]) * width / 1206)
    center = PHONE[1] + ((button[1] + button[3]) / 2) * (PHONE[3] - PHONE[1]) / 2622
    top = round(center - bh / 2)
    need(925 + hh < 1680 and 2300 <= top < top + bh <= 2787,
         '3b detail cards must remain on canvas without clipping the native remove button')
    return [
        {'source': 'concept-a-trash-detail.png', 'crop': header,
         'box': [120, 925, 1200, 925 + hh]},
        {'source': 'concept-a-trash-detail.png', 'crop': button,
         'box': [120, top, 1200, top + bh]},
    ]


def footer_geometry(footer, tree, expected_text, button_frame):
    """Require the complete genuine footer above the actual bottom control bar."""
    need(type(footer) is dict and footer.get('key') == 'basket_media_footer' and
         footer.get('actualRole') == 'StaticText' and footer.get('actualLabel') == expected_text,
         'Actual native explanatory footer label/role missing')
    f = footer.get('frame')
    need(type(f) is dict and set(f) == {'x', 'y', 'width', 'height'} and
         all(type(v) in (int, float) and math.isfinite(v) for v in f.values()) and
         0 <= f['x'] < f['x'] + f['width'] <= 402.1 and 0 <= f['y'] and f['height'] >= 10,
         'Native explanatory footer frame missing')
    bottom = button_frame['y'] - 32
    need(type(footer.get('unobscuredMaxY')) in (int, float) and
         abs(footer['unobscuredMaxY'] - bottom) <= .11 and
         f['y'] + f['height'] <= bottom,
         'Complete native Trash footer intersects the bottom bar')
    matches = [line for line in tree.splitlines() if line.lstrip().startswith('StaticText,') and
               quoted(line, 'label') == expected_text and
               all(abs(frame_from_line(line)[k] - f[k]) <= .11 for k in f)]
    need(len(matches) == 1, 'Footer geometry must bind one actual saved native text leaf')


def validate(root, row, catalog):
    root = Path(root)
    need(row['language'] != 'en' and row['store_locale'] not in EN_STORES,
         'Variant 3b cannot replace approved English iOS-dialog image 3')
    path = root / 'localized-trash-3b.json'
    proof = json.loads(path.read_text(encoding='utf-8'))
    need(proof.get('schema') == 2 and proof.get('status') == 'PASS'
         and proof.get('variant') == variant(row['language'])
         and proof.get('language') == row['language'] and proof.get('storeLocale') == row['store_locale']
         and proof.get('appleLocale') == row['apple_locale']
         and proof.get('source') == 'screenshots/concept-a-trash.png'
         and proof.get('detailSource') == 'screenshots/concept-a-trash-detail.png'
         and proof.get('method') == 'one immutable native screenshot and saved app AX; same-state detail, no input'
         and proof.get('dialogOpened') is False
         and all(type(proof.get(k)) is int and proof[k] == 0 for k in
                 ('dialogButtonsTapped', 'appAlertCount', 'appSheetCount', 'systemAlertCount', 'systemSheetCount')),
         'Exact same-state native 3b/no-dialog receipt required')
    for key, file in (('screenshotSHA256', 'screenshots/concept-a-trash.png'),
                      ('detailSHA256', 'screenshots/concept-a-trash-detail.png'),
                      ('sourceAXSHA256', 'screenshots/concept-a-trash.txt'),
                      ('detailAXSHA256', 'screenshots/concept-a-trash-detail.txt'),
                      ('systemAXSHA256', 'localized-trash-3b-system.txt')):
        need(proof.get(key) == sha(root / file), 'Actual 3b native bytes changed: ' + file)
    need(proof['screenshotSHA256'] == proof['detailSHA256']
         and proof['sourceAXSHA256'] == proof['detailAXSHA256'],
         '3b detail must be the identical immutable full-phone native state, not a stitched screen')
    tree = (root / 'screenshots/concept-a-trash.txt').read_text(encoding='utf-8').split('Path to element:', 1)[0]
    system = (root / 'localized-trash-3b-system.txt').read_text(encoding='utf-8').split('Path to element:', 1)[0]
    need("label: 'GaleriQ'" in tree and "identifier: 'store.capture.concept-a-trash'" in tree
         and not re.search(r'\b(?:Alert|Sheet),', tree + system), 'Actual saved native 3b trees contain a dialog or wrong app')
    all_labels = '\n'.join(quoted(line, 'label') or '' for line in tree.splitlines())
    need(not SYSTEM_ENGLISH.search(all_labels) and not FORBIDDEN.search(all_labels),
         'English system or forbidden price/free words in native 3b app labels')
    anchors = proof.get('anchors')
    expected = templates(catalog, row['language'])
    need(type(anchors) is list and len(anchors) == 4 and {a.get('key') for a in anchors} == set(expected),
         'Whole title, real count, not-deleted text AND actual remove button must be proved')
    for a in anchors:
        key, text, f = a['key'], a.get('actualLabel'), a.get('frame')
        role = 'Button' if key == 'basket_empty_media' else 'StaticText'
        need(a.get('actualRole') == role and type(f) is dict and set(f) == {'x', 'y', 'width', 'height'}
             and all(type(v) in (int, float) and math.isfinite(v) for v in f.values())
             and 0 <= f['x'] < f['x'] + f['width'] <= 402.1
             and 0 <= f['y'] < f['y'] + f['height'] <= 874
             and f['height'] >= (30 if key == 'basket' else 10)
             and count_format_matches(text, expected[key]), 'Native 3b anchor label/count/full geometry differs: ' + key)
        matches = [line for line in tree.splitlines() if line.lstrip().startswith(role + ',')
                   and quoted(line, 'label') == text
                   and all(abs(frame_from_line(line)[k] - f[k]) <= .11 for k in f)]
        need(len(matches) == 1, '3b text must bind exactly one visible native AX leaf: ' + key)
        if role == 'Button':
            need(a.get('enabled') is True and a.get('hittable') is True and ', Disabled' not in matches[0],
                 'Real 3b remove control must remain enabled/hittable and untouched')
    observations = json.loads((root / 'concept-a-evidence.json').read_text(encoding='utf-8'))
    _, app_category = text_size_policy(row['language'])
    system_size = text_size_readback(row['language'])
    need(type(observations) is list and
         (root / 'content-size.txt').read_text(encoding='utf-8').strip() == system_size and
         proof.get('preferredContentSizeCategory') == app_category,
         'Real supported simulator text-size readback and app category required')
    for checkpoint in ('l10n-initial-library', 'l10n-trash-3b-captured'):
        samples = [item.get('state') for item in observations if item.get('checkpoint') == checkpoint]
        need(bool(samples) and type(samples[-1]) is dict and
             samples[-1].get('preferredContentSizeCategory') == app_category,
             'Actual app system text-size final readback differs: ' + checkpoint)
    footer_text = catalog.get('basket_media_footer', {}).get('localizations', {}).get(row['language'], {}).get('stringUnit', {}).get('value')
    need(type(footer_text) is str and bool(footer_text), 'Shipped explanatory footer missing')
    footer_geometry(proof.get('nativeFooter'), tree, footer_text,
                    next(a['frame'] for a in anchors if a['key'] == 'basket_empty_media'))
    ocr = proof.get('recognizedLines')
    need(type(ocr) is list and bool(ocr) and all(type(line.get('text')) is str and line['text'] for line in ocr)
         and proof.get('ocrMethod') == 'Vision on the immutable native Trash screenshot after capture',
         'Actual saved 3b screenshot OCR required independently of expected UI strings')
    actual_text = '\n'.join(line['text'] for line in ocr)
    need(not SYSTEM_ENGLISH.search(actual_text) and not FORBIDDEN.search(actual_text),
         'English system or forbidden price/free text detected in immutable 3b pixels')
    details = detail_specs(anchors)
    need(proof.get('nativeDetails') == details and proof.get('fullViewport') == [0, 0, 1206, 2622]
         and proof.get('sourceVisualQA') == 'NOT RUN', 'Actual complete phone and native 3b crop geometry not bound')
    return {'status': 'PASS', 'variant': variant(row['language']), 'proof_sha256': sha(path),
            'content_size_sha256': sha(root / 'content-size.txt'),
            'complete_footer': 'PASS; actual native leaf above bottom bar; source visual review NOT RUN',
            'source_sha256': proof['screenshotSHA256'], 'detail_sha256': proof['detailSHA256'],
            'native_details': details, 'full_viewport': [0, 0, 1206, 2622],
            'native_system_dialog': 'ABSENT; AX and immutable-pixel OCR checked, source VQA NOT RUN',
            'visual_qa': 'NOT RUN'}
