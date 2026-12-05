#!/usr/bin/env python
"""Independent technical readback of localized Concept A preview bytes.

Does NOT import the localized renderer. Recomputes source/alias/copy/font/run
bindings, native image interiors, all PNG/JPEG pixels and preview geometry.
Technical PASS is NOT native-dialog visual approval or Store publication approval.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct

from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageFilter, ImageOps

import audit_concept_a_locale_copy as copy_gate
import audit_concept_a_held_receipts as held_audit
import concept_a_locales as locale_map
import locale_text_hb as hb

ROOT = Path(__file__).resolve().parents[2]
MASTER = ROOT / 'app-store/concepts/A/r5-copy-en.json'
BUNDLE = ROOT / 'app-store/concepts/A/locales/r5-copy-50.json'
FONTS = ROOT / 'app-store/concepts/A/fonts/manifest.json'
SIZE = (1320, 2868)
PHONE = (180, 700, 1140, 2787)
HEAD = (96, 255, 1224, 495)
SUB = (96, 528, 1224, 655)
MAPPING: dict[str, str] = {}  # Source filenames must match the approved r5 master exactly.
SHA = re.compile(r'[0-9a-f]{64}\Z')
TEST = 'AppStoreCaptureTests/test09ConceptALocalizedStoreScreenshots'


def need(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path: Path) -> dict:
    def checked_pairs(items):
        keys = [key for key, _ in items]
        if len(keys) != len(set(keys)):
            raise ValueError('Auditor rejects duplicate JSON keys: ' + str(path))
        return dict(items)

    def invalid_number(value):
        raise ValueError('Auditor rejects non-JSON number: ' + value)

    value = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=checked_pairs,
                       parse_constant=invalid_number)
    need(type(value) is dict, 'JSON object required: ' + str(path))
    return value


def load_observations(path: Path, expected_sha256: str) -> list[dict]:
    """Read the emitted observation ARRAY, bound to canonical native provenance."""
    need(type(expected_sha256) is str and SHA.fullmatch(expected_sha256) and
         sha(path) == expected_sha256,
         'Actual native observation bytes differ from captured provenance')
    value = json.loads(path.read_text(encoding='utf-8'))
    need(type(value) is list and bool(value) and
         all(type(item) is dict and type(item.get('checkpoint')) is str and
             bool(item['checkpoint']) and type(item.get('state')) is dict for item in value),
         'Nonempty native checkpoint/state observation array required: ' + str(path))
    return value


def native_name(name: str) -> str:
    return 'screenshots/' + MAPPING.get(name, name)


def independent_text_size(language: str, readback: str, category: str) -> None:
    """Independent exact command-wire/UIKit gate; no casefold or shared policy."""
    wire, app = ('extra-Small', 'UICTContentSizeCategoryXS') if language == 'de' else (
        ('large', 'UICTContentSizeCategoryL') if language == 'en' else ('medium', 'UICTContentSizeCategoryM'))
    need(type(readback) is str and readback.strip() == wire and category == app,
         'Actual simulator text-size and public UIKit category disagree')


def normalized(path: Path, alpha: bool = False) -> Image.Image:
    with Image.open(path) as opened:
        opened.load()
        img = ImageOps.exif_transpose(opened)
        icc = img.info.get('icc_profile')
        if icc:
            img = ImageCms.profileToProfile(img, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                            ImageCms.createProfile('sRGB'),
                                            outputMode='RGBA' if alpha else 'RGB')
        return img.convert('RGBA' if alpha else 'RGB')


def native_records(root: Path, p: dict, alias: dict, store: str, expected: set[str]) -> dict:
    target = locale_map.resolve(store)
    locale, run = p.get('locale'), p.get('run')
    need(p.get('status') == 'PASS' and p.get('schema_version') == 3 and p.get('errors') == [] and
         p.get('scene') == 'concept-a-r5-3b-localized-twelve-native-ui-sources' and
         type(locale) is dict and type(run) is dict,
         'Own-language native capture provenance not PASS')
    representative = locale.get('store_locale')
    need(representative in locale_map.LOCALES and locale == locale_map.resolve(representative) and
         locale['language'] == target['language'] and
         run.get('language') == target['language'] and run.get('store_locale') == representative and
         run.get('region') == locale['region'] and run.get('apple_locale') == locale['apple_locale'] and
         run.get('branch') == 'hermes/store-concept-a-en' and
         type(run.get('commit')) is str and re.fullmatch('[0-9a-f]{40}', run['commit']) and
         type(run.get('run_id')) is str and re.fullmatch('[1-9][0-9]*', run['run_id']) and
         type(run.get('run_attempt')) is str and re.fullmatch('[1-9][0-9]*', run['run_attempt']) and
         run.get('workflow_url', '').endswith('/actions/runs/' + run['run_id'] +
                                             '/attempts/' + run['run_attempt']) and
         type(run.get('store_locales')) is list and store in run['store_locales'] and
         len(run['store_locales']) == len(set(run['store_locales'])) and
         all(locale_map.resolve(s)['language'] == target['language'] for s in run['store_locales']),
         'English substitution or unbound native run/attempt/representative')
    provenance_sha = sha(root / 'capture_provenance.json')
    need(alias.get('schema') == 1 and alias.get('store_locale') == store and
         alias.get('ui_language') == target['language'] and alias.get('store_region') == target['region'] and
         alias.get('capture_store_locale') == representative and
         alias.get('capture_region') == locale['region'] and
         alias.get('capture_apple_locale') == locale['apple_locale'] and
         alias.get('same_native_region') is (target['region'] == locale['region']) and
         alias.get('native_provenance_sha256') == provenance_sha and
         alias.get('native_capture_status') == 'PASS' and
         alias.get('run_id') == run['run_id'] and alias.get('run_attempt') == run['run_attempt'] and
         alias.get('capture_commit') == run['commit'] and
         alias.get('image3_variant') == p.get('image3_variant') and
         alias.get('native_sources_sha256') == {r['file']: r['sha256'] for r in p.get('screens', [])} and
         str(alias.get('marketing_copy_status', '')).startswith('NOT RUN'),
         'Own Store alias does not bind the exact native provenance bytes')
    need(p.get('native_xctest') == {'status': 'PASS', 'test': TEST,
                                    'passed': 1, 'failed': 0, 'skipped': 0},
         'Native test09 not exactly one passed/no skips')
    for gate in ('fixture', 'native_xctest', 'source_pixels', 'approved_scene_states',
                 'native_settings', 'ui_localization', 'actual_photokit', 'app_and_device', 'image3_variant', 'editor_rail'):
        need(p.get('gates', {}).get(gate, {}).get('status') == 'PASS', 'Native gate not PASS: ' + gate)
    # Recompute both actual physical gestures from raw observations and PNG/AX.
    # A collector's PASS or self-consistent receipt is not independent evidence.
    held_audit.audit(root, target['language'], p)
    independent_editor_rail(root, target, p)
    need(p['gates'].get('run_pins', {}).get('commit') == run['commit'] and
         p['gates']['run_pins'].get('run_attempt') == run['run_attempt'] and
         p.get('visual_qa') == 'NOT RUN' and
         str(p.get('native_dialog_language_and_appearance', '')).startswith('NOT RUN' if target['language'] == 'en' else 'NOT APPLICABLE'),
         'Native capture/readback or visual status contradicts manifest')
    binding = root / 'store-locale-binding.json'
    need(sha(binding) == run.get('store_locale_binding_sha256'), 'Native alias registry hash changed')
    b = load(binding)
    need(b.get('store_locales') == run['store_locales'] and
         b.get('native_capture_store_locale') == representative and
         b.get('requested_store_regions', {}).get(store) == target['region'],
         'Native region-sharing record changed')
    rows = p.get('screens', []) + p.get('detail_screens', [])
    need(type(p.get('screens')) is list and type(p.get('detail_screens', [])) is list and
         len(rows) == 12 and {r.get('file') for r in rows} == expected and
         len({r.get('sha256') for r in rows}) == (12 if target['language'] == 'en' else 11),
         'Twelve native sources required; only non-English same-state Trash/detail may share bytes')
    groups = {}
    for record in rows:
        groups.setdefault(record.get('sha256'), set()).add(record.get('file'))
    repeated = [names for names in groups.values() if len(names) > 1]
    need(not repeated if target['language'] == 'en' else repeated == [
        {'screenshots/concept-a-trash.png', 'screenshots/concept-a-trash-detail.png'}],
         'Undeclared duplicate native scene or substituted system dialog')
    result = {}
    for row in rows:
        name = row['file']
        path = root / name
        need(path.resolve().is_relative_to(root.resolve()) and path.is_file() and not path.is_symlink() and
             type(row.get('sha256')) is str and SHA.fullmatch(row['sha256']) and
             sha(path) == row['sha256'] and
             (row.get('width'), row.get('height')) == (1206, 2622) and
             row.get('run_id') == run['run_id'] and row.get('run_attempt') == run['run_attempt'] and
             row.get('capture_commit') == run['commit'] and row.get('capture_language') == target['language'] and
             row.get('mode') in ('RGB', 'RGBA'), 'Native source hash/geometry differs: ' + name)
        with Image.open(path) as image:
            image.load()
            need(image.format == 'PNG' and image.size == (1206, 2622) and
                 image.mode == row['mode'] and
                 ('A' not in image.getbands() or image.getchannel('A').getextrema() == (255, 255)),
                 'Unapproved native source pixels/mode: ' + name)
        result[name] = row['sha256']
    brand = p.get('native_dial_logo')
    need(type(brand) is dict and brand.get('file') == 'branding/native-wordmark.png' and
         type(brand.get('sha256')) is str and SHA.fullmatch(brand['sha256']) and
         sha(root / brand['file']) == brand['sha256'] and
         p['gates']['source_pixels'].get('native_wordmark_sha256') == brand['sha256'],
         'Original native VaultDialWordmark hash unbound')
    with Image.open(root / brand['file']) as logo:
        logo.load()
        need(logo.format == 'PNG' and logo.mode == 'RGBA' and
             logo.getchannel('A').getextrema()[0] < 255, 'Transparent native dial absent')
    result[brand['file']] = brand['sha256']
    return result


def independent_editor_rail(root: Path, target: dict, provenance: dict) -> dict:
    """Recompute the saved editor pose/pixels without collector/renderer imports."""
    receipt = root / 'localized-editor-rail.json'
    r = load(receipt)
    need(type(r.get('schema')) is int and r['schema'] == 1 and r.get('status') == 'PASS' and
         r.get('language') == target['language'] and r.get('storeLocale') == provenance['locale']['store_locale'] and
         r.get('appleLocale') == provenance['locale']['apple_locale'] and
         r.get('visualApproval') == 'NOT RUN' and
         r.get('method') == 'ordinary horizontal scroll; observed whole labels; unchanged Warm publication' and
         sha(receipt) == provenance.get('gates', {}).get('editor_rail', {}).get('receipt_sha256'),
         'Independent editor receipt/run-language binding failed')
    def path(name):
        need(type(name) is str and name and ':' not in name and '\\' not in name, 'Unsafe independent editor path')
        p = root / name
        need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()), 'Independent editor source absent')
        return p
    def frame(line):
        m = re.search(r'\{\{\s*(-?[0-9.]+),\s*(-?[0-9.]+)\},\s*\{\s*([0-9.]+),\s*([0-9.]+)\}\}', line)
        need(m is not None, 'Independent editor AX rectangle missing')
        x, y, w, h = map(float, m.groups())
        need(all(math.isfinite(v) for v in (x, y, w, h)) and w > 0 and h > 0, 'Independent editor finite nonempty rectangle')
        return x, y, x + w, y + h
    def geometry(name, check_labels):
        lines = path(name).read_text(encoding='utf-8').split('Path to element:', 1)[0].splitlines()
        def one(role, identifier=None):
            values = [i for i, l in enumerate(lines) if l.lstrip().startswith(role + ',') and
                      (identifier is None or "identifier: '" + identifier + "'" in l)]
            need(len(values) == 1, 'Independent editor missing/duplicate AX ' + str(identifier or role))
            return values[0]
        window = frame(lines[one('Window (Main)')])
        scroll = one('ScrollView', 'editor.tools')
        viewport = frame(lines[scroll])
        depth = len(lines[scroll]) - len(lines[scroll].lstrip())
        contents = []
        for line in lines[scroll + 1:]:
            indent = len(line) - len(line.lstrip())
            if line.strip() and indent <= depth: break
            if line.lstrip().startswith('Other,') and indent == depth + 2: contents.append(frame(line))
        need(len(contents) == 1, 'Independent editor content frame absent/ambiguous')
        content = contents[0]
        need(content[0] <= viewport[0] + .11 and content[2] >= viewport[2] - .11 and
             content[2] - content[0] >= viewport[2] - viewport[0] and
             abs(content[1] - viewport[1]) <= .11 and abs(content[3] - viewport[3]) <= .11,
             'Independent editor content is not settled within real scroll limits')
        stage = frame(lines[one('Other', 'editor.stage')])
        need(window == (0, 0, 402, 874) and all(window[0] <= b[0] < b[2] <= window[2] and
             window[1] <= b[1] < b[3] <= window[3] for b in (viewport, stage)), 'Independent editor viewport/stage outside phone')
        controls = []
        for tool in ('crop', 'adjust', 'filter', 'retouch', 'markup', 'frame', 'resize'):
            i = one('Button', 'editor.tool.' + tool); line = lines[i]
            b = frame(line)
            selected = re.search(r', Selected(?:,|$)', line) is not None
            need(selected is (tool == 'filter'), 'Independent editor selected tool changed')
            label = re.search(r"\blabel: '((?:\\.|[^'\\])*)'", line)
            need(label is not None and label[1], 'Independent editor label absent')
            depth = len(line) - len(line.lstrip()); texts = []
            for child in lines[i + 1:]:
                if child.strip() and len(child) - len(child.lstrip()) <= depth: break
                if child.lstrip().startswith('StaticText,') and "label: '" + label[1] + "'" in child:
                    texts.append(frame(child))
            need(len(texts) == 1, 'Independent editor needs one actual native text leaf')
            t = texts[0]
            need(b[0] - .11 <= t[0] < t[2] <= b[2] + .11 and b[1] - .11 <= t[1] < t[3] <= b[3] + .11,
                 'Independent editor label not contained by native Button')
            if check_labels:
                need(viewport[1] <= t[1] < t[3] <= viewport[3] and
                     (t[2] <= viewport[0] - .8 or t[0] >= viewport[2] + .8 or
                      viewport[0] + .8 <= t[0] < t[2] <= viewport[2] - .8), 'Independent editor clipped label glyph region')
                if selected:
                    need(viewport[0] <= b[0] < b[2] <= viewport[2], 'Independent editor selected chip clipped')
            controls.append({'identifier': 'editor.tool.' + tool,
                             'label': re.sub(r'\\(.)', r'\1', label[1]), 'selected': selected,
                             'buttonFrame': b, 'textFrame': t})
        return {'window': window, 'viewport': viewport, 'content': content, 'stage': stage, 'controls': controls}
    def compare(saved, actual):
        need(type(saved) is dict and set(saved) == set(actual), 'Independent editor geometry schema differs')
        def rect_equal(value, box):
            need(type(value) is dict and set(value) == {'x', 'y', 'width', 'height'} and
                 all(type(v) in (int, float) and math.isfinite(v) for v in value.values()) and
                 value['width'] > 0 and value['height'] > 0, 'Independent editor receipt rectangle invalid')
            observed = (value['x'], value['y'], value['x'] + value['width'], value['y'] + value['height'])
            need(all(abs(a - b) <= .11 for a, b in zip(observed, box)), 'Independent editor saved rectangle differs from AX')
        for key in ('window', 'viewport', 'content', 'stage'): rect_equal(saved[key], actual[key])
        need(type(saved['controls']) is list and len(saved['controls']) == 7, 'Independent editor seven real controls required')
        for s, a in zip(saved['controls'], actual['controls']):
            need(type(s) is dict and set(s) == set(a) and s['identifier'] == a['identifier'] and
                 s['label'] == a['label'] and s['selected'] is a['selected'], 'Independent editor saved controls differ')
            for key in ('buttonFrame', 'textFrame'): rect_equal(s[key], a[key])
    def desired_delta(g):
        # The receipt's precise CGRects were independently compared with rounded
        # saved AX immediately before this call. Never compute a 0.001-pt target
        # from AX's 0.1-pt printed coordinates; do not relax the delta contract.
        def box(value): return value['x'], value['y'], value['x'] + value['width'], value['y'] + value['height']
        v, c, f = box(g['viewport']), box(g['content']), box(g['controls'][2]['buttonFrame'])
        lo, hi = max(v[0] - f[0], -(v[2] - v[0]) * .65, v[2] - c[2]), min(
            v[2] - f[2], (v[2] - v[0]) * .65, v[0] - c[0])
        def whole(delta):
            return v[0] <= f[0] + delta < f[2] + delta <= v[2] and all(
                t[2] + delta <= v[0] - 1 or t[0] + delta >= v[2] + 1 or
                v[0] + 1 <= t[0] + delta < t[2] + delta <= v[2] - 1
                for t in (box(a['textFrame']) for a in g['controls']))
        endpoints = {lo, hi}
        for t in (box(a['textFrame']) for a in g['controls']):
            endpoints.update((v[0] - 1 - t[2], v[0] + 1 - t[0], v[2] - 1 - t[2], v[2] + 1 - t[0]))
        endpoints = sorted(x for x in endpoints if lo <= x <= hi)
        bands = [(a, b) for a, b in zip(endpoints, endpoints[1:]) if b > a and whole((a + b) / 2)]
        need(bands, 'Independent editor lacks a reachable whole-label band')
        band = min(bands, key=lambda ab: (ab[0] - ab[1], abs(sum(ab))))
        return sum(band) / 2
    def sample(value, prefix, check_labels=False):
        need(type(value) is dict, 'Independent editor actual sample object required')
        match = re.fullmatch(r'stills/' + re.escape(prefix) + r'-([1-5])\.png', value.get('file', ''))
        need(match is not None and value.get('previousFile') == f'stills/{prefix}-{int(match[1]) - 1}.png' and
             value.get('axFile') == value['file'][:-4] + '.txt', 'Independent editor distinct consecutive bounded stills required')
        need(value.get('sha256') == sha(path(value['file'])) and value.get('axSHA256') == sha(path(value['axFile'])) and
             all(type(value.get(k)) in (int, float) and math.isfinite(value[k]) for k in ('captureStarted', 'captureFinished')) and
             0 < value['captureStarted'] <= value['captureFinished'], 'Independent editor sample bytes/timing changed')
        g = geometry(value['axFile'], check_labels)
        compare(value.get('geometry'), g)
        with Image.open(path(value['file'])) as a, Image.open(path(value['previousFile'])) as b:
            need(a.size == b.size == (1206, 2622) and a.convert('RGB').tobytes() == b.convert('RGB').tobytes(),
                 'Independent editor stable native pair changed')
        return g
    source, ax = 'screenshots/concept-a-editor.png', 'screenshots/concept-a-editor.txt'
    need(r.get('source') == source and r.get('sourceAX') == ax and r.get('sourceSHA256') == sha(path(source)) and
         r.get('sourceAXSHA256') == sha(path(ax)), 'Independent final editor bytes changed')
    final_source = geometry(ax, True)
    before = sample(r.get('before'), 'editor-rail-before')
    final = sample(r.get('final'), 'editor-rail-final', True)
    compare(r['final']['geometry'], final_source)
    attempts = r.get('attempts')
    need(type(attempts) is list and len(attempts) <= 4, 'Independent editor bounded input receipts absent')
    previous, finished = before, r['before']['captureFinished']
    for i, attempt in enumerate(attempts):
        need(type(attempt) is dict and type(attempt.get('index')) is int and attempt['index'] == i,
             'Independent editor input order invalid')
        compare(attempt.get('beforeGeometry'), previous)
        delta = attempt.get('requestedDelta')
        need(type(delta) in (int, float) and math.isfinite(delta) and abs(delta - desired_delta(attempt['beforeGeometry'])) < .001,
             'Independent editor input not in actual reachable widest safe band')
        after = sample(attempt.get('after'), f'editor-rail-drag-{i}')
        need(all(type(attempt.get(k)) in (int, float) and math.isfinite(attempt[k]) for k in ('started', 'finished')) and
             finished <= attempt['started'] <= attempt['after']['captureStarted'] <= attempt['after']['captureFinished'] <= attempt['finished'] and
             previous['controls'][2]['buttonFrame'][0] != after['controls'][2]['buttonFrame'][0],
             'Independent editor actual drag timing/progress invalid')
        previous, finished = after, attempt['finished']
    compare(r['final']['geometry'], previous)
    need(finished <= r['final']['captureStarted'], 'Independent editor final acquisition preceded the scroll')
    need(path(r['final']['file']).read_bytes() == path(source).read_bytes(), 'Independent editor source is not stable native capture')
    need(before['stage'] == final['stage'], 'Independent editor photo stage moved')
    box = tuple(round(v * 3) for v in final['stage'])
    with Image.open(path(r['before']['file'])) as a, Image.open(path(source)) as b:
        need(a.convert('RGB').crop(box).tobytes() == b.convert('RGB').crop(box).tobytes(), 'Independent protected editor photo pixels changed')
    observations = load_observations(root / 'concept-a-evidence.json',
        provenance.get('gates', {}).get('actual_photokit', {}).get('native_observation_sha256'))
    keys = ('assetID', 'loadState', 'originalReady', 'previewReady', 'rendering', 'requestedRecipeHash', 'publishedRecipeHash',
            'renderGeneration', 'publishedRenderGeneration', 'publishedFilter', 'publishedFilterStrength', 'publishedIsIdentity',
            'sourceOriginalPixelSHA256', 'publishedPreviewPixelSHA256')
    def last(checkpoint):
        matches = [(i, row['state']) for i, row in enumerate(observations) if row['checkpoint'] == checkpoint]
        need(matches, 'Independent editor actual source checkpoint absent: ' + checkpoint)
        return matches[-1]
    initial_i, initial = last('l10n-initial-library')
    photos = [a for a in initial.get('inventory', []) if a.get('filename') == 'CA_30_pretty_08.jpg']
    need(len(photos) == 1 and type(photos[0].get('id')) is str and photos[0]['id'] and
         photos[0].get('isScreenshot') is False and photos[0].get('isVideo') is False,
         'Independent expected editor photo not in real PhotoKit inventory')
    selected_i, selected = last('editor-original-selected')
    selection = selected.get('selection', {})
    need(initial_i < selected_i and selection.get('assetIDs') == [photos[0]['id']] and
         selection.get('sourceFiles') == ['CA_30_pretty_08.jpg'] and selection.get('page') == 'concept-a-editor',
         'Independent editor expected asset/selection disagree')
    found = []
    for key, checkpoint in [('editorBefore', 'l10n-editor-rail-before'), ('editorAfter', 'l10n-editor-rail-after')]:
        need(r.get('beforeCheckpoint' if key == 'editorBefore' else 'afterCheckpoint') == checkpoint,
             'Independent editor receipt checkpoint identity differs')
        matches = [(i, row['state'].get('editorV4', {})) for i, row in enumerate(observations) if row['checkpoint'] == checkpoint]
        need(matches, 'Independent actual editor publication checkpoint missing')
        i, e = matches[-1]
        core = {k: e.get(k) for k in keys}
        need(selected_i < i and e.get('assetID') == photos[0]['id'] and
             json.dumps(core, sort_keys=True) == json.dumps(r.get(key), sort_keys=True) and
             e.get('tool') == 'filter' and e.get('publishedFilter') == 'warm' and e.get('publishedIsIdentity') is False and
             e.get('loadState') == e.get('modelLoadState') == 'ready' and
             all(e.get(k) is True for k in ('previewAssigned', 'publicationMatchesRequest', 'originalReady', 'previewReady')) and
             all(e.get(k) is False for k in ('dirty', 'comparing', 'previewRendering', 'rendering')) and e.get('errors') == [] and
             e.get('publicationOrigin') == 'renderAssignment' and type(e.get('publishedFilterStrength')) in (int, float) and
             e['publishedFilterStrength'] == 1 and type(e.get('renderGeneration')) is int and e['renderGeneration'] > 0 and
             e['renderGeneration'] == e.get('publishedRenderGeneration') and
             e.get('requestedRecipeHash') == e.get('publishedRecipeHash') and
             all(type(e.get(k)) is str and SHA.fullmatch(e[k]) for k in
                 ('requestedRecipeHash', 'publishedRecipeHash', 'sourceOriginalPixelSHA256', 'publishedPreviewPixelSHA256')),
             'Independent real Warm/asset/recipe/publication binding failed')
        found.append((i, core))
    need(found[0][0] < found[1][0] and json.dumps(found[0][1], sort_keys=True) == json.dumps(found[1][1], sort_keys=True),
         'Independent actual editor state changed during rail alignment')
    return {'status': 'PASS', 'receipt_sha256': sha(receipt), 'visual_approval': 'NOT RUN'}


def independent_footer(footer: dict, tree: str, expected: str, button: dict) -> None:
    """Recompute full native footer bounds without importing the source contract."""
    need(type(footer) is dict and footer.get('key') == 'basket_media_footer' and
         footer.get('actualRole') == 'StaticText' and footer.get('actualLabel') == expected,
         'Complete native explanatory footer missing')
    leaves = []
    for line in tree.splitlines():
        label = re.search(r'''\blabel:\s*(['"])((?:\\.|(?!\1).)*)\1''', line)
        if not line.lstrip().startswith('StaticText,') or not label or re.sub(r'\\(.)', r'\1', label[2]) != expected:
            continue
        frame = re.search(r'\{\{\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*\},\s*\{\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\}\}', line)
        if frame:
            leaves.append(dict(zip(('x', 'y', 'width', 'height'), map(float, frame.groups()))))
    need(len(leaves) == 1 and type(footer.get('frame')) is dict, 'Actual native footer leaf ambiguous')
    f = leaves[0]
    limit = button['y'] - 32
    need(all(type(footer['frame'].get(k)) in (int, float) and abs(f[k] - footer['frame'][k]) <= .11 for k in f) and
         type(footer.get('unobscuredMaxY')) in (int, float) and abs(footer['unobscuredMaxY'] - limit) <= .11 and
         0 <= f['x'] < f['x'] + f['width'] <= 402.1 and 0 <= f['y'] and f['height'] >= 10 and
         f['y'] + f['height'] <= limit,
         'Actual complete native Trash footer clipped by bottom bar')


def independent_3b(root: Path, target: dict) -> dict:
    """Independently read actual saved native AX/pixels, not renderer assertions."""
    p = load(root / 'localized-trash-3b.json')
    need(target['language'] != 'en' and p.get('variant') == '3b-native-app-trash-no-dialog' and
         p.get('schema') == 2 and p.get('status') == 'PASS' and
         p.get('language') == target['language'] and p.get('appleLocale') == target['apple_locale'] and
         p.get('source') == 'screenshots/concept-a-trash.png' and
         p.get('detailSource') == 'screenshots/concept-a-trash-detail.png' and
         p.get('dialogOpened') is False and type(p.get('dialogButtonsTapped')) is int and p['dialogButtonsTapped'] == 0 and
         all(type(p.get(k)) is int and p[k] == 0 for k in ('appAlertCount', 'appSheetCount', 'systemAlertCount', 'systemSheetCount')),
         'Non-English 3b may not contain or open a confirmation dialog')
    for key, file in (('screenshotSHA256', 'screenshots/concept-a-trash.png'),
                      ('detailSHA256', 'screenshots/concept-a-trash-detail.png'),
                      ('sourceAXSHA256', 'screenshots/concept-a-trash.txt'),
                      ('detailAXSHA256', 'screenshots/concept-a-trash-detail.txt'),
                      ('systemAXSHA256', 'localized-trash-3b-system.txt')):
        need(p.get(key) == sha(root / file), '3b actual native evidence hash mismatch: ' + file)
    need(p['screenshotSHA256'] == p['detailSHA256'] and p['sourceAXSHA256'] == p['detailAXSHA256'] and
         p.get('fullViewport') == [0, 0, 1206, 2622], '3b must retain one entire immutable native phone')
    tree = (root / 'screenshots/concept-a-trash.txt').read_text(encoding='utf-8').split('Path to element:', 1)[0]
    system = (root / 'localized-trash-3b-system.txt').read_text(encoding='utf-8').split('Path to element:', 1)[0]
    need(not re.search(r'\b(?:Alert|Sheet),', tree + system) and "label: 'GaleriQ'" in tree,
         '3b saved actual AX contains a native dialog or wrong app')
    def label(line):
        m = re.search(r'''\blabel:\s*(['"])((?:\\.|(?!\1).)*)\1''', line)
        return re.sub(r'\\(.)', r'\1', m[2]) if m else None
    anchors = p.get('anchors')
    need(type(anchors) is list and len(anchors) == 4 and {a.get('key') for a in anchors} ==
         {'basket', 'basket_count', 'basket_intro', 'basket_empty_media'}, 'Actual whole Trash card/button anchors missing')
    strings = load(ROOT / 'PhotoMaid/Resources/Localizable.xcstrings')['strings']
    def text(key):
        return strings.get(key, {}).get('localizations', {}).get(target['language'], {}).get('stringUnit', {}).get('value')
    lang = target['language'].split('-')[0]
    category = 'two' if lang in ('ar', 'he', 'sl') else 'few' if lang in ('cs', 'sk', 'hr', 'bs', 'sr', 'ro', 'ru', 'uk', 'pl') else 'other'
    frames = {}
    for a in anchors:
        key = a['key']
        template = (text(key + '#' + category) or text(key + '#other')) if key == 'basket_empty_media' else text(key)
        need(type(template) is str and template and type(a.get('actualLabel')) is str, 'Shipped 3b native text absent')
        pieces = re.split(r'%(?:[1-9][0-9]*\$)?(?:lld|ld|d|i)', template)
        pattern = r'(\d+)'.join(re.escape(part) for part in pieces)
        actual = re.fullmatch(pattern, a['actualLabel'])
        need(actual is not None and all(int(n) == 2 for n in actual.groups()), 'Native 3b shipped text/count mismatch')
        role = 'Button' if key == 'basket_empty_media' else 'StaticText'
        candidates = []
        for line in tree.splitlines():
            if not line.lstrip().startswith(role + ',') or label(line) != a['actualLabel']:
                continue
            m = re.search(r'\{\{\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*\},\s*\{\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\}\}', line)
            if m:
                f = dict(zip(('x', 'y', 'width', 'height'), map(float, m.groups())))
                if f['height'] >= (30 if key == 'basket' else 10):
                    candidates.append((f, line))
        need(len(candidates) == 1 and a.get('actualRole') == role, 'Actual 3b native text-bearing leaf ambiguous')
        frame, line = candidates[0]
        need(all(abs(frame[k] - a['frame'][k]) <= .11 for k in frame) and
             0 <= frame['x'] < frame['x'] + frame['width'] <= 402.1 and
             0 <= frame['y'] < frame['y'] + frame['height'] <= 874,
             '3b complete native text/control is clipped or its frame is invented')
        if role == 'Button':
            need(', Disabled' not in line and a.get('enabled') is True and a.get('hittable') is True,
                 '3b remove Button must be real, enabled and untouched')
        frames[key] = a['frame']
    provenance = load(root / 'capture_provenance.json')
    observations = load_observations(root / 'concept-a-evidence.json',
        provenance.get('gates', {}).get('actual_photokit', {}).get('native_observation_sha256'))
    # Independent policy, never imported from the collector or renderer.
    system_size, app_category = ('extra-Small', 'UICTContentSizeCategoryXS') if target['language'] == 'de' else (
        'medium', 'UICTContentSizeCategoryM')
    independent_text_size(target['language'], (root / 'content-size.txt').read_text(encoding='utf-8'),
                          p.get('preferredContentSizeCategory'))
    need(type(observations) is list and p.get('preferredContentSizeCategory') == app_category and
         (root / 'content-size.txt').read_text(encoding='utf-8').strip() == system_size,
         'Actual simulator standard text-size and public app readback missing')
    for name in ('l10n-initial-library', 'l10n-trash-3b-captured'):
        samples = [item.get('state') for item in observations if item.get('checkpoint') == name]
        need(bool(samples) and type(samples[-1]) is dict and
             samples[-1].get('preferredContentSizeCategory') == app_category,
             'Final native app text-size readback differs: ' + name)
    need(type(text('basket_media_footer')) is str and bool(text('basket_media_footer')), 'Native footer localization missing')
    independent_footer(p.get('nativeFooter'), tree, text('basket_media_footer'), frames['basket_empty_media'])
    labels = '\n'.join(label(line) or '' for line in tree.splitlines())
    ocr = p.get('recognizedLines')
    need(type(ocr) is list and ocr and p.get('ocrMethod') == 'Vision on the immutable native Trash screenshot after capture',
         'Immutable native 3b pixel OCR missing')
    visible = labels + '\n' + '\n'.join(line['text'] for line in ocr)
    need(not re.search(r'allow\s*[“\"\']?galeriq|don[’\']?t\s+allow|allow.{0,70}to\s+delete|delete\s+\d+\s+photos?', visible, re.I)
         and not copy_gate.FORBIDDEN.search(visible) and not re.search(r'[$€£¥]', visible),
         'English system text or forbidden price/free term in non-English image 3')
    texts = [frames[k] for k in ('basket', 'basket_count', 'basket_intro')]
    h = [0, math.floor(min(f['y'] for f in texts) * 3) - 18, 1206,
         math.ceil(max(f['y'] + f['height'] for f in texts) * 3) + 18]
    f = frames['basket_empty_media']
    b = [0, math.floor(f['y'] * 3) - 18, 1206, math.ceil((f['y'] + f['height']) * 3) + 18]
    hh, bh = round((h[3]-h[1])*1080/1206), round((b[3]-b[1])*1080/1206)
    top = round(700 + (b[1]+b[3])/2*2087/2622 - bh/2)
    specs = [{'source': 'concept-a-trash-detail.png', 'crop': h, 'box': [120, 925, 1200, 925+hh]},
             {'source': 'concept-a-trash-detail.png', 'crop': b, 'box': [120, top, 1200, top+bh]}]
    need(0 <= h[1] < h[3] < b[1] < b[3] <= 2622 and 925+hh < 1680 and
         2300 <= top < top+bh <= 2787 and p.get('nativeDetails') == specs,
         '3b foreground card/button must contain the actual native boundaries without upscale')
    return specs


def check_png(path: Path, expected_hash: str) -> Image.Image:
    data = path.read_bytes()
    need(hashlib.sha256(data).hexdigest() == expected_hash and data[:8] == b'\x89PNG\r\n\x1a\n' and
         data[12:16] == b'IHDR' and struct.unpack('>IIBB', data[16:26]) == (1320, 2868, 8, 2),
         'PNG byte hash/8-bit RGB IHDR differs: ' + str(path))
    with Image.open(io.BytesIO(data)) as image:
        image.load()
        icc = image.info.get('icc_profile')
        need(image.format == 'PNG' and image.size == SIZE and image.mode == 'RGB' and icc and
             'sRGB' in ImageCms.getProfileName(ImageCms.ImageCmsProfile(io.BytesIO(icc))),
             'Final PNG missing explicit sRGB ICC/no-alpha contract')
        return image.copy()


def compare_patch(final: Image.Image, native: Image.Image, source_crop: list[int],
                  target_box: list[int], label: str, pad: int = 40) -> None:
    l, t, r, b = source_crop
    x0, y0, x1, y1 = target_box
    need(0 <= l < r <= native.width and 0 <= t < b <= native.height and
         0 <= x0 < x1 <= SIZE[0] and 0 <= y0 < y1 <= SIZE[1] and
         x1-x0 <= r-l and y1-y0 <= b-t and
         abs((r-l)/(b-t) - (x1-x0)/(y1-y0)) < .004,
         'No-upscale native crop/target geometry changed: ' + label)
    expected = native.crop((l, t, r, b)).resize((x1-x0, y1-y0), Image.Resampling.LANCZOS)
    w, h = expected.size
    need(w > 2*pad and h > 2*pad, 'Protected native region too small: ' + label)
    rect = (pad, pad, w-pad, h-pad)
    actual = final.crop((x0, y0, x1, y1))
    need(ImageChops.difference(expected.crop(rect), actual.crop(rect)).getbbox() is None,
         'Interior native pixels differ: ' + label)


def phone_interior(final: Image.Image, native: Image.Image, donor: Image.Image,
                   details: list[dict], name: str) -> None:
    x0, y0, x1, y1 = PHONE
    w, h = x1-x0, y1-y0
    expected = native.resize((w, h), Image.Resampling.LANCZOS)
    actual = final.crop(PHONE)
    difference = ImageChops.difference(actual, expected)
    # Shadow and rounded-frame transforms can modify the edge. Details sit in
    # front of the full phone; their shadows can extend ~75 px past each box.
    valid = Image.new('L', (w, h), 0)
    draw = ImageDraw.Draw(valid)
    draw.rectangle((45, 170, w-46, h-46), fill=255)
    for detail in details:
        a, b, c, d = detail['target_box']
        draw.rectangle((max(0, a-x0-90), max(0, b-y0-90),
                        min(w-1, c-x0+90), min(h-1, d-y0+90)), fill=0)
    # Hardware cutout (same-run native source) is explicitly excluded from the
    # app-pixel comparison, but the rest of the status area is verified.
    draw.rectangle((290, 0, 670, 180), fill=0)
    need(valid.getbbox() is not None, 'No unobscured phone interior remains: ' + name)
    need(ImageChops.multiply(difference, valid.convert('RGB')).getbbox() is None,
         'Native full-phone pixels differ outside legitimate overlays: ' + name)
    # Separately reconstruct the native donor's hardware-only cutout and rim;
    # skipping its ROI in the app comparison must never permit a drawn island.
    need(donor.size == native.size == (1206, 2622) and
         max(donor.getpixel((603, 100))) < 3,
         'Same-run native system cutout donor missing: ' + name)
    mask = Image.new('L', donor.size, 0)
    donor_px, mask_px = donor.load(), mask.load()
    for yy in range(35, 161):
        for xx in range(400, 806):
            mask_px[xx, yy] = max(0, min(255, round((15-max(donor_px[xx, yy]))*255/15)))
    bounds = mask.getbbox()
    need(bounds is not None and 410 <= bounds[0] <= 420 and 38 <= bounds[1] <= 46 and
         785 <= bounds[2] <= 797 and 148 <= bounds[3] <= 157,
         'Actual native island geometry changed: ' + name)
    rim = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(5)), mask)
    rim = rim.point(lambda v: round(v*.23))
    composited = native.copy()
    composited.paste((88, 88, 89), (0, 0, native.width, native.height), rim)
    composited.paste(donor, (0, 0), mask)
    island = composited.resize((w, h), Image.Resampling.LANCZOS)
    # Central protected ROI is clear of the rounded phone corners and any
    # foreground details on these r5 images (details start at y=925 or later).
    hardware = (round(400*w/1206), round(35*h/2622),
                round(806*w/1206), round(161*h/2622))
    need(ImageChops.difference(island.crop(hardware), actual.crop(hardware)).getbbox() is None,
         'Native hardware-cutout pixels differ from same-language donor: ' + name)


def expected_strip(folder: Path, filenames: list[str], width: int) -> Image.Image:
    gap, h = 12, round(width * SIZE[1] / SIZE[0])
    image = Image.new('RGB', (gap + (width + gap) * len(filenames), h+2*gap), (243, 248, 252))
    for i, name in enumerate(filenames):
        with Image.open(folder / name) as im:
            im.load()
            image.paste(im.resize((width, h), Image.Resampling.LANCZOS), (gap+i*(width+gap), gap))
    return image


def jpeg_matches(actual: Path, reference: Image.Image, digest: str, label: str) -> None:
    need(sha(actual) == digest, 'JPEG bytes not bound: ' + label)
    with Image.open(actual) as im:
        im.load()
        need(im.format == 'JPEG' and im.mode == 'RGB' and im.size == reference.size,
             'JPEG geometry/format changed: ' + label)
        # Spatial order and complete canvas are independently reconstructed;
        # encoded JPEG is compared losslessly by re-encoding these exact tiles.
        stream = io.BytesIO()
        reference.save(stream, format='JPEG', quality=93, subsampling=0, progressive=False)
        need(stream.getvalue() == actual.read_bytes(),
             'JPEG spatial order, tile pixels or encoder settings differ: ' + label)


def independent_run_review(root: Path, provenance: dict, natives: dict) -> dict:
    run = provenance['run']
    response = load(root / 'native-run-attempt.json')
    jobs = load(root / 'native-run-jobs.json')
    need(type(response.get('id')) is int and str(response['id']) == run['run_id'] and
         type(response.get('run_attempt')) is int and str(response['run_attempt']) == run['run_attempt'] and
         response.get('head_sha') == run['commit'] and response.get('head_branch') == run['branch'] and
         response.get('status') == 'completed' and response.get('conclusion') == 'success' and
         response.get('event') == 'workflow_dispatch' and response.get('path') == '.github/workflows/app-store-refresh.yml',
         'Auditor requires the exact successful native run attempt, never another attempt')
    entries = jobs.get('jobs')
    need(type(entries) is list and bool(entries) and type(jobs.get('total_count')) is int and
         jobs['total_count'] == len(entries), 'Auditor requires the complete exact-attempt job inventory')
    identities = []
    for entry in entries:
        need(isinstance(entry, dict) and type(entry.get('id')) is int and entry['id'] > 0,
             'Auditor requires positive integer API job identities')
        identities.append(entry['id'])
        need(type(entry.get('run_id')) is int and str(entry['run_id']) == run['run_id'] and
             type(entry.get('run_attempt')) is int and entry['run_attempt'] > 0 and
             str(entry['run_attempt']) == run['run_attempt'] and entry.get('head_sha') == run['commit'] and
             entry.get('status') == 'completed' and entry.get('conclusion') in ('success', 'skipped') and
             isinstance(entry.get('name'), str), 'Auditor rejects wrong job identity/attempt/result')
    need(len(set(identities)) == len(entries), 'Auditor rejects duplicated job IDs as inventory completeness')
    captured = [entry for entry in entries if entry['name'].startswith('Native shard ')]
    need(bool(captured), 'Auditor requires actual native capture jobs')
    for entry in captured:
        steps = entry.get('steps')
        need(entry['conclusion'] == 'success' and isinstance(entry.get('runner_name'), str) and
             bool(entry['runner_name'].strip()) and isinstance(steps, list) and bool(steps) and
             all(isinstance(step, dict) and step.get('status') == 'completed' for step in steps),
             'Auditor cannot accept unacquired runner or unexecuted native capture')
        matches = [step for step in steps if step.get('name') ==
                   'Select stable Xcode; build once, then sequentially reboot and capture each language']
        need(len(matches) == 1 and matches[0].get('conclusion') == 'success',
             'Auditor requires one completed successful native capture/build step')
    review = load(root / 'source-visual-review.json')
    need(type(review.get('schema')) is int and review['schema'] == 2 and review.get('status') == 'PASS' and
         all(review.get(k) == run[k] for k in ('run_id', 'run_attempt', 'commit')) and
         review.get('image3_variant') == provenance.get('image3_variant') and
         review.get('method') == 'actual native pixels and saved AX reviewed; no generated UI' and
         review.get('source_sha256') == {k: v for k, v in natives.items() if k.startswith('screenshots/')},
         'Auditor requires actual source pixel/AX approval bound to these twelve files')
    # Independent consumer: do not import or trust the renderer's review parser.
    expected = {k: v for k, v in natives.items() if k.startswith('screenshots/')}
    need(type(review.get('ui_language')) is str and review['ui_language'] == run['language'],
         'Auditor review UI-language binding differs from native run')
    need(isinstance(review.get('reviewer'), str) and bool(review['reviewer'].strip()) and
         isinstance(review.get('reviewed_at'), str), 'Auditor requires named, timestamped source inspection')
    when = datetime.datetime.fromisoformat(review['reviewed_at'])
    need(when.utcoffset() is not None, 'Auditor rejects timezone-free review timestamps')
    rows = review.get('findings')
    need(isinstance(rows, list) and len(rows) == 12 and len(expected) == 12,
         'Auditor requires exactly twelve structured per-role reviews')
    coverage = []
    for row in rows:
        need(isinstance(row, dict), 'Auditor rejects null, scalar or list review findings')
        file = row.get('file')
        need(isinstance(file, str) and file in expected and file not in coverage,
             'Auditor rejects duplicated, substituted or unknown review roles')
        coverage.append(file)
        native = root / file
        need(native.is_file() and not native.is_symlink() and native.resolve().is_relative_to(root.resolve()) and
             row.get('source_sha256') == expected[file] and sha(native) == expected[file],
             'Auditor reviewed PNG must be the actual hash-bound source file')
        ax_relative = Path(file).with_suffix('.txt').as_posix()
        ax_path = root / ax_relative
        need(row.get('ax_file') == ax_relative and ax_path.is_file() and not ax_path.is_symlink() and
             ax_path.resolve().is_relative_to(root.resolve()) and isinstance(row.get('ax_sha256'), str) and
             sha(ax_path) == row['ax_sha256'], 'Auditor requires matching per-role native AX path/hash')
        for criterion in ('full_size', 'search_size', 'native_language', 'layout', 'nested_media', 'visible_copy'):
            need(row.get(criterion) == 'PASS', 'Auditor missing actual per-role review PASS: ' + criterion)
        for detail in ('full_size_notes', 'search_size_notes'):
            need(isinstance(row.get(detail), str) and len(row[detail].strip()) >= 20,
                 'Auditor requires substantive individual full/search inspection notes')
    need(set(coverage) == set(expected), 'Auditor source-role review coverage is incomplete')
    return {name: sha(root / name) for name in
            ('native-run-attempt.json', 'native-run-jobs.json', 'source-visual-review.json')}


def audit(source_root: Path, output: Path) -> dict:
    locale_map.validate()
    copy_gate.audit(BUNDLE)
    master, bundle, index = load(MASTER), load(BUNDLE), load(output / 'preview-index.json')
    slots = master['slots']
    need(master['canvas'] == list(SIZE) and master['phone_box'] == list(PHONE) and
         master['phone_corner_radius'] == 94 and master['text_edge'] == 96 and
         master['headline_top'] == 255 and master['subtitle_top'] == 528 and len(slots) == 10,
         'Approved r5 master geometry changed')
    source_names = {native_name(s['source']) for s in slots}
    source_names.update(native_name(d['source']) for s in slots for d in s.get('details', []))
    need(len(source_names) == 12 and
         {'screenshots/concept-a-large-files.png', 'screenshots/concept-a-trash.png'} <= source_names,
         'Twelve authentic source scenes including separate detail scenes required')
    stores = [row['store_locale'] for row in index['locales']]
    need(index.get('schema') == 1 and index.get('status') == 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN' and
         len(stores) == len(set(stores)) and all(s in locale_map.LOCALES for s in stores) and
         index.get('store_locale_count') == len(stores) and
         index.get('ui_language_count') == len({locale_map.resolve(s)['language'] for s in stores}) and
         index.get('slot_count') == 10 * len(stores) and
         index.get('full_50_locale_set') is (len(stores) == 50) and
         (len(stores) != 50 or set(stores) == set(locale_map.LOCALES)) and
         index.get('master_sha256') == sha(MASTER) and
         index.get('copy_bundle_sha256') == sha(BUNDLE), 'Global index/copy/locale count differs')
    need({p.name for p in output.iterdir()} == set(stores) | {'preview-index.json', '00-locale-contact-sheet.jpg'},
         'Unexpected/missing root preview asset')
    language_screens = {}
    reports = []
    for store, summary in zip(stores, index['locales']):
        target = locale_map.resolve(store)
        root, folder = source_root / target['language'], output / store
        p = load(root / 'capture_provenance.json')
        alias_file = root / f'store-locale-provenance/{store}.json'
        alias = load(alias_file)
        expected_sources = (source_names - {'screenshots/concept-a-delete-confirm.png'} |
                            {'screenshots/concept-a-trash-detail.png'}) if target['language'] != 'en' else source_names
        natives = native_records(root, p, alias, store, expected_sources)
        image3_specs = independent_3b(root, p['locale']) if target['language'] != 'en' else None
        language_screens.setdefault(target['language'], natives)
        manifest_path = folder / 'preview-manifest.json'
        manifest = load(manifest_path)
        expected_variant = 'r5-english-ios-dialog' if target['language'] == 'en' else '3b-native-app-trash-no-dialog'
        need(p.get('image3_variant') == manifest.get('image3_variant') == expected_variant and
             p['gates']['image3_variant'].get('variant') == expected_variant and
             manifest.get('review_bindings') == independent_run_review(root, p, natives),
             'Independent native variant/source-review/run-attempt binding differs')
        need(summary == {'store_locale': store, 'ui_language': target['language'],
                         'preview_manifest_sha256': sha(manifest_path),
                         'native_provenance_sha256': sha(root / 'capture_provenance.json'),
                         'alias_sha256': sha(alias_file)},
             'Index does not bind exact per-locale bytes')
        need(manifest.get('schema') == 1 and manifest.get('status') == 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN' and
             manifest.get('technical_rendering') == 'PASS; ten full-resolution PNGs and two previews generated' and
             manifest.get('store_locale') == store and manifest.get('ui_language') == target['language'] and
             manifest.get('rtl') is target['rtl'] and manifest.get('canvas') == list(SIZE) and
             manifest.get('phone_box') == list(PHONE) and manifest.get('phone_corner_radius') == 94 and
             manifest.get('native_capture_store_locale') == p['locale']['store_locale'] and
             manifest.get('capture') == {k: p['run'][k] for k in ('language', 'commit', 'branch', 'run_id', 'run_attempt')} |
                    {'representative': p['locale']['store_locale']} and
             manifest.get('provenance_sha256') == sha(root / 'capture_provenance.json') and
             manifest.get('store_alias_sha256') == sha(alias_file) and
             manifest.get('master_sha256') == sha(MASTER) and
             manifest.get('copy_bundle_sha256') == sha(BUNDLE) and
             manifest.get('font_manifest_sha256') == sha(FONTS) and
             manifest.get('renderer_sha256') == sha(ROOT / 'scripts/store/render_concept_a_localized_1320.py') and
             manifest.get('text_helper_sha256') == sha(Path(hb.__file__)) and
             manifest.get('english_geometry_helper_sha256') == sha(ROOT / 'scripts/store/render_concept_a_1320.py') and
             manifest.get('srgb_icc_sha256') == hashlib.sha256(
                 Image.open(ROOT / 'app-store/concepts/A/r5/en-US/03-confirm-delete.png').info['icc_profile']).hexdigest(),
             'Per-locale design/copy/font/ICC/native run pins differ')
        for gate in ('source_visual_qa', 'native_dialog_language_visual', 'final_visual_qa',
                     'search_scale_visual_qa', 'owner_approval', 'store_upload'):
            need(manifest.get(gate) == 'NOT RUN', 'Technical preview claimed unperformed gate: ' + gate)
        declared = manifest.get('native_inputs')
        need(type(declared) is dict and set(declared) == set(natives) and
             all(declared[k]['sha256'] == v and sha(root / k) == v for k, v in natives.items()),
             'One of twelve native source hashes/wordmark differs from manifest')
        face_files = {str(Path(face['path']).resolve()) for result in manifest['outputs']
                      for key in ('headline', 'subtitle') for face in result[key]['faces']}
        need(manifest.get('font_files') == [{'path': path, 'sha256': sha(Path(path))}
                                            for path in sorted(face_files)] and
             len(face_files) > 0 and all(Path(path).is_file() for path in face_files),
             'Actual script-aware font bytes not bound')
        font_meta = load(FONTS)
        for kind in ('font', 'license'):
            path = FONTS.parent / font_meta[kind]['path']
            need(sha(path) == font_meta[kind]['sha256'], 'Urdu font/OFL bytes changed')
        need({f.name for f in folder.iterdir()} ==
             {s['file'] for s in slots} | {'00-overview.jpg', '00-search-preview.jpg',
                                          'preview-manifest.json'},
             'Wrong localized export/preview member count')
        output_rows = manifest['outputs']
        need(len(output_rows) == 10 and [row['file'] for row in output_rows] == [s['file'] for s in slots],
             'Ten ordered output PNGs required')
        for i, (spec, text, row) in enumerate(zip(slots, bundle['locales'][store]['slots'], output_rows)):
            need(row['file'] == text['file'] and row['source'] == native_name(spec['source']) and
                 row['source_sha256'] == natives[row['source']] and
                 row['phone_box'] == list(PHONE) and row['phone_corner_radius'] == 94 and
                 row['system_cutout_source'] == 'screenshots/concept-a-swipe.png' and
                 not copy_gate.FORBIDDEN.search(' '.join(text['headline_lines']) + ' ' + text['subtitle']),
                 'Output order/native state/claim changed: ' + str(i))
            final = check_png(folder / row['file'], row['sha256'])
            heading = hb.layout_text(' '.join(text['headline_lines']), store, HEAD, 110, 42,
                                     role='headline', forced_lines=text['headline_lines']).receipt()
            subtitle = hb.layout_text(text['subtitle'], store, SUB, 57, 35,
                                      role='subtitle', max_lines=2).receipt()
            edge = 1224 if target['rtl'] else 96
            need(heading == row['headline'] and subtitle == row['subtitle'] and
                 row['wordmark']['optical_edge'] == heading['optical_edge'] == subtitle['optical_edge'] == edge,
                 'Shaped glyph placement/semantic lines/RTL rail changed')
            # Check actual wordmark composite over the independently reconstructed
            # accepted background, including antialiased dial markings.
            logo = normalized(root / 'branding/native-wordmark.png', alpha=True)
            bounds = logo.getchannel('A').getbbox()
            need(bounds and row['wordmark']['native_alpha_crop'] == list(bounds), 'Wordmark alpha source crop drift')
            crop = logo.crop(bounds)
            size = (500, round(crop.height * 500 / crop.width))
            need(size[0] <= crop.width and size[1] <= crop.height, 'Native dial enlarged')
            logo = crop.resize(size, Image.Resampling.LANCZOS)
            ink = logo.getchannel('A').getbbox()
            left = edge - ink[2] if target['rtl'] else edge - ink[0]
            need(row['wordmark']['target_box'] == [left, 56, left+size[0], 56+size[1]],
                 'RTL native logo optical edge changed')
            top, bottom = (224, 239, 249), (234, 244, 251)
            gradient = Image.new('RGB', (size[0], size[1]))
            pixels = []
            for y in range(56, 56 + size[1]):
                t = y / (SIZE[1]-1)
                t = t*t*(3-2*t)
                pixels.extend([tuple(round(a+(b-a)*t) for a,b in zip(top,bottom))] * size[0])
            gradient.putdata(pixels)
            gradient.paste(logo, (0, 0), logo)
            need(ImageChops.difference(gradient, final.crop((left, 56, left+size[0], 56+size[1]))).getbbox() is None,
                 'Composited native dial pixels altered')
            actual_details = row['native_details']
            details_spec = image3_specs if i == 2 and image3_specs is not None else spec.get('details', [])
            need(len(actual_details) == len(details_spec), 'Native detail count changed')
            if i == 2 and target['language'] == 'en':
                approved = ROOT / 'app-store/concepts/A/r5/en-US/03-confirm-delete.png'
                historical = ROOT / 'app-store/concepts/A/locales/r5-english3-binding.json'
                need(sha(approved) == '1d4ae5bf368d8126d951ec5bcf69bf24a037e5ece024443ca2b4a6666ac14144' and
                     manifest.get('english3_binding_sha256') == sha(historical) and
                     row.get('retained_english_evidence') == load(historical) and
                     row.get('retained_english_native_region') == [0, 700, 1320, 2868] and
                     ImageChops.difference(final.crop((0, 700, 1320, 2868)),
                         normalized(approved).crop((0, 700, 1320, 2868))).getbbox() is None,
                     'Approved English r5 native Trash + iOS-dialog composition must remain exact')
                if store in ('en-US', 'en-GB', 'en-CA'):
                    need(sha(folder / row['file']) == sha(approved), 'English image 3 must remain byte-identical to approved r5')
                continue
            if i == 2:
                need(row.get('image3_variant') == '3b-native-app-trash-no-dialog' and
                     row.get('retained_english_native_region') is None and
                     all(not d.get('system_dialog') and d['source'] == 'screenshots/concept-a-trash-detail.png'
                         for d in actual_details), 'System-English pixels explicitly forbidden in non-English image 3')
            for original, detail in zip(details_spec, actual_details):
                relative = native_name(original['source'])
                need(detail['source'] == relative and detail['source_sha256'] == natives[relative] and
                     detail['native_crop'] == original['crop'] and detail['target_box'] == original['box'] and
                     detail['system_dialog'] is bool(original.get('system_dialog')) and
                     detail['native_dialog_cutout'] is False,
                     'Native detail source/crop modified')
                compare_patch(final, normalized(root / relative), original['crop'],
                              original['box'], store + '/' + row['file'] + ':' + relative,
                              pad=12 if i == 2 else 120)
            phone_interior(final, normalized(root / row['source']),
                           normalized(root / 'screenshots/concept-a-swipe.png'), actual_details,
                           store + '/' + row['file'])
        previews = manifest['previews']
        need(len(previews) == 2, 'First-three search and ten-panel overview required')
        for j, (name, rows, width) in enumerate((('00-overview.jpg', output_rows, 185),
                                                 ('00-search-preview.jpg', output_rows[:3], 115))):
            preview = previews[j]
            files = [r['file'] for r in rows]
            need(preview['file'] == name and preview['tile_width'] == width and
                 preview['files'] == files, 'Preview declared spatial order/width differs')
            jpeg_matches(folder / name, expected_strip(folder, files, width), preview['sha256'],
                         store + '/' + name)
        reports.append({'store_locale': store, 'ui_language': target['language'],
                        'native_provenance_sha256': sha(root / 'capture_provenance.json'),
                        'png_count': 10, 'status': 'TECHNICAL_PASS_VISUAL_NOT_RUN'})
    for filename in source_names - {'screenshots/concept-a-delete-confirm.png'}:
        distinct = [value[filename] for value in language_screens.values()]
        need(len(distinct) == len(set(distinct)), 'Cross-language UI source substituted: ' + filename)
    # Contact sheet: independently derive every actual cell coordinate and
    # first-three PNG tile from approved outputs, not the index's claimed rows.
    cols, cell_w, cell_h = 5, 420, 280
    contact = Image.new('RGB', (cols*cell_w, ((len(stores)+cols-1)//cols)*cell_h), (243,248,252))
    for i, store in enumerate(stores):
        x,y = (i%cols)*cell_w, (i//cols)*cell_h
        ImageDraw.Draw(contact).text((x+12, y+5), store+'  |  '+locale_map.resolve(store)['language'],
                                     fill=(28,25,22))
        for j, spec in enumerate(slots[:3]):
            with Image.open(output / store / spec['file']) as image:
                image.load()
                contact.paste(image.resize((105, round(105*SIZE[1]/SIZE[0])),
                                           Image.Resampling.LANCZOS), (x+12+j*132,y+37))
    c = index['contact_sheet']
    need(c['file'] == '00-locale-contact-sheet.jpg' and c['columns'] == cols and
         c['rows'] == (len(stores)+cols-1)//cols and c['cell'] == [cell_w,cell_h] and
         c['store_locale_count'] == len(stores), 'Contact-sheet geometry/locale count differs')
    jpeg_matches(output / c['file'], contact, c['sha256'], 'all-locale contact sheet')
    return {'status': 'TECHNICAL_PASS_VISUAL_NOT_RUN', 'store_locale_count': len(stores),
            'ui_language_count': len(language_screens), 'png_count': len(stores)*10,
            'source_visual_qa': 'NOT RUN', 'native_dialog_language_visual': 'NOT RUN',
            'final_visual_qa': 'NOT RUN', 'owner_approval': 'NOT RUN',
            'locales': reports}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.source_root.resolve(), args.output.resolve())
    print('LOCALIZED_TECHNICAL_PASS', result['store_locale_count'], 'Store locales,',
          result['ui_language_count'], 'UI languages,', result['png_count'],
          'PNG native-pixel/ICC/hash-bound checks; VISUAL_NOT_RUN')


if __name__ == '__main__':
    main()
