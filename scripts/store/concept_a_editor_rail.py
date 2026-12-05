"""Read immutable native editor evidence; never changes pixels or approves visuals."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re

from PIL import Image

NAMES = ('crop', 'adjust', 'filter', 'retouch', 'markup', 'frame', 'resize')
CORE = ('assetID', 'loadState', 'originalReady', 'previewReady', 'rendering', 'requestedRecipeHash',
        'publishedRecipeHash', 'renderGeneration', 'publishedRenderGeneration', 'publishedFilter',
        'publishedFilterStrength', 'publishedIsIdentity', 'sourceOriginalPixelSHA256', 'publishedPreviewPixelSHA256')
METHOD = 'ordinary horizontal scroll; observed whole labels; unchanged Warm publication'
FRAME = re.compile(r'\{\{\s*([^,{}]+),\s*([^{}]+)\},\s*\{\s*([^,{}]+),\s*([^{}]+)\}\}')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def equal(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def rect(value):
    need(type(value) is dict and set(value) == {'x', 'y', 'width', 'height'} and all(
        type(v) in (int, float) and math.isfinite(v) for v in value.values()) and
        value['width'] > 0 and value['height'] > 0, 'Finite nonempty editor rectangle required')
    return value


def contains(outer, inner, tolerance=0):
    return (outer['x'] - tolerance <= inner['x'] and outer['y'] - tolerance <= inner['y'] and
            inner['x'] + inner['width'] <= outer['x'] + outer['width'] + tolerance and
            inner['y'] + inner['height'] <= outer['y'] + outer['height'] + tolerance)


def attribute(line, name):
    match = re.search(r'\b' + name + r''':\s*(['"])((?:\\.|(?!\1).)*)\1''', line)
    return re.sub(r'\\(.)', r'\1', match[2]) if match else None


def line_rect(line):
    match = FRAME.search(line)
    need(match is not None, 'Saved native editor AX frame missing')
    try:
        value = dict(zip(('x', 'y', 'width', 'height'), map(float, match.groups())))
    except ValueError as error:
        raise ValueError('Invalid native editor frame') from error
    return rect(value)


def parse(tree):
    lines = tree.split('Path to element:', 1)[0].splitlines()
    def one(role, identifier=None):
        found = [i for i, line in enumerate(lines) if line.lstrip().startswith(role + ',') and
                 (identifier is None or attribute(line, 'identifier') == identifier)]
        need(len(found) == 1, 'Missing/duplicate saved editor AX ' + str(identifier or role))
        return found[0]
    window = line_rect(lines[one('Window (Main)')])
    rail_index = one('ScrollView', 'editor.tools')
    viewport = line_rect(lines[rail_index])
    depth = len(lines[rail_index]) - len(lines[rail_index].lstrip())
    children = []
    for line in lines[rail_index + 1:]:
        indent = len(line) - len(line.lstrip())
        if line.strip() and indent <= depth: break
        if line.lstrip().startswith('Other,') and indent == depth + 2: children.append(line)
    need(len(children) == 1, 'Unique observed rail content bounds required')
    content = line_rect(children[0])
    need(content['width'] >= viewport['width'] and
         content['x'] <= viewport['x'] + .11 and content['x'] + content['width'] >= viewport['x'] + viewport['width'] - .11 and
         abs(content['y'] - viewport['y']) <= .11 and abs(content['height'] - viewport['height']) <= .11,
         'Observed settled scroll content cannot be overscrolled')
    stage = line_rect(lines[one('Other', 'editor.stage')])
    need(contains(window, viewport) and contains(window, stage), 'Editor viewport/stage outside native window')
    controls = []
    for name in NAMES:
        identifier = 'editor.tool.' + name
        index = one('Button', identifier)
        line = lines[index]
        label = attribute(line, 'label')
        indent = len(line) - len(line.lstrip())
        descendants = []
        for child in lines[index + 1:]:
            if child.strip() and len(child) - len(child.lstrip()) <= indent:
                break
            if child.lstrip().startswith('StaticText,') and attribute(child, 'label') == label:
                descendants.append(child)
        need(type(label) is str and bool(label) and len(descendants) == 1,
             'Unique actual editor text-bearing leaf required: ' + name)
        button, text = line_rect(line), line_rect(descendants[0])
        need(contains(button, text, .11), 'Native editor text is not within its actual Button')
        controls.append({'identifier': identifier, 'label': label, 'buttonFrame': button,
                         'textFrame': text, 'selected': bool(re.search(r', Selected(?:,|$)', line))})
    need([c['selected'] for c in controls] == [name == 'filter' for name in NAMES],
         'Actual selected editor tool changed')
    return {'window': window, 'viewport': viewport, 'content': content, 'stage': stage, 'controls': controls}


def fits(g, delta=0):
    need(type(delta) in (int, float) and math.isfinite(delta), 'Finite actual rail delta required')
    v = g['viewport']
    f = {**g['controls'][2]['buttonFrame'], 'x': g['controls'][2]['buttonFrame']['x'] + delta}
    if not contains(v, f):
        return False
    for item in g['controls']:
        t = item['textFrame']; left, right = t['x'] + delta, t['x'] + delta + t['width']
        if not (v['y'] <= t['y'] and t['y'] + t['height'] <= v['y'] + v['height'] and
                (right <= v['x'] - 1 or left >= v['x'] + v['width'] + 1 or
                 v['x'] + 1 <= left and right <= v['x'] + v['width'] - 1)):
            return False
    return True


def target_delta(g):
    v, selected, c = g['viewport'], g['controls'][2]['buttonFrame'], g['content']
    lo = max(v['x'] - selected['x'], -v['width'] * .65, v['x'] + v['width'] - c['x'] - c['width'])
    hi = min(v['x'] + v['width'] - selected['x'] - selected['width'], v['width'] * .65, v['x'] - c['x'])
    edges = {lo, hi}
    for item in g['controls']:
        t = item['textFrame']; left, right = t['x'], t['x'] + t['width']
        edges.update((v['x'] - 1 - right, v['x'] + 1 - left,
                      v['x'] + v['width'] - 1 - right, v['x'] + v['width'] + 1 - left))
    edges = sorted(x for x in edges if lo <= x <= hi)
    bands = [(a, b) for a, b in zip(edges, edges[1:]) if b > a and fits(g, (a + b) / 2)]
    need(bands, 'No whole-label editor pose preserves Filter')
    a, b = sorted(bands, key=lambda band: (-(band[1] - band[0]), abs(sum(band))))[0]
    return (a + b) / 2


def compare_geometry(saved, observed):
    need(type(saved) is dict and set(saved) == set(observed), 'Actual editor geometry schema mismatch')
    for key in ('window', 'viewport', 'content', 'stage'):
        s, o = rect(saved[key]), observed[key]
        need(all(abs(s[k] - o[k]) <= .11 for k in s), 'Saved native editor geometry differs: ' + key)
    need(type(saved['controls']) is list and len(saved['controls']) == len(NAMES), 'Seven actual editor tools required')
    for a, b in zip(saved['controls'], observed['controls']):
        need(type(a) is dict and set(a) == set(b) and all(equal(a[k], b[k]) for k in ('identifier', 'label', 'selected')),
             'Actual editor tool label/selection differs')
        for key in ('buttonFrame', 'textFrame'):
            s = rect(a[key])
            need(all(abs(s[k] - b[key][k]) <= .11 for k in s), 'Actual editor label frame differs')


def audit(root, row, observations):
    root = Path(root)
    def file(name):
        need(type(name) is str and name and '\\' not in name and ':' not in name,
             'Unsafe editor evidence name')
        p = root / name
        need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()), 'Editor evidence file absent/unsafe')
        return p
    def load(name):
        def unique(pairs):
            value = {}
            for k, v in pairs:
                need(k not in value, 'Duplicate editor evidence JSON key')
                value[k] = v
            return value
        return json.loads(file(name).read_bytes(), object_pairs_hook=unique,
                          parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite editor JSON')))
    proof = load('localized-editor-rail.json')
    need(type(proof) is dict and type(proof.get('schema')) is int and proof['schema'] == 1 and
         proof.get('status') == 'PASS' and proof.get('method') == METHOD and proof.get('visualApproval') == 'NOT RUN' and
         all(proof.get(k) == row[v] for k, v in [('language', 'language'), ('storeLocale', 'store_locale'), ('appleLocale', 'apple_locale')]),
         'Actual localized editor receipt required; technical proof is not visual approval')
    source, source_ax = 'screenshots/concept-a-editor.png', 'screenshots/concept-a-editor.txt'
    need(proof.get('source') == source and proof.get('sourceAX') == source_ax and
         proof.get('sourceSHA256') == sha(file(source)) and proof.get('sourceAXSHA256') == sha(file(source_ax)),
         'Actual editor source bytes changed')
    def sample(value, prefix):
        need(type(value) is dict, 'Native editor sample dictionary required')
        match = re.fullmatch(r'stills/' + re.escape(prefix) + r'-([1-5])\.png', value.get('file', ''))
        need(match is not None and value.get('previousFile') == f'stills/{prefix}-{int(match[1]) - 1}.png' and
             value.get('axFile') == value['file'][:-4] + '.txt', 'Distinct consecutive bounded actual editor stills required')
        need(type(value) is dict and value.get('sha256') == sha(file(value.get('file'))) and
             value.get('axSHA256') == sha(file(value.get('axFile'))), 'Actual editor sample bytes changed')
        g = parse(file(value['axFile']).read_text(encoding='utf-8'))
        compare_geometry(value.get('geometry'), g)
        need(all(type(value.get(k)) in (int, float) and math.isfinite(value[k]) for k in ('captureStarted', 'captureFinished')) and
             0 < value['captureStarted'] <= value['captureFinished'], 'Actual editor sampling time missing')
        with Image.open(file(value['file'])) as a, Image.open(file(value.get('previousFile'))) as b:
            need(a.size == b.size == (1206, 2622) and a.convert('RGB').tobytes() == b.convert('RGB').tobytes(),
                 'Editor immutable consecutive native stills differ')
        return g
    before = sample(proof.get('before'), 'editor-rail-before')
    final = sample(proof.get('final'), 'editor-rail-final')
    compare_geometry(proof['final']['geometry'], parse(file(source_ax).read_text(encoding='utf-8')))
    need(file(proof['final']['file']).read_bytes() == file(source).read_bytes() and fits(final),
         'Final editor is not the actual whole-label native still')
    attempts = proof.get('attempts')
    need(type(attempts) is list and len(attempts) <= 4, 'Bounded real editor input receipts required')
    previous = before; finished = proof['before']['captureFinished']
    for i, attempt in enumerate(attempts):
        need(type(attempt) is dict and type(attempt.get('index')) is int and attempt['index'] == i,
             'Ordered native editor input required')
        compare_geometry(attempt.get('beforeGeometry'), previous)
        delta = attempt.get('requestedDelta')
        need(type(delta) in (int, float) and math.isfinite(delta) and abs(delta - target_delta(attempt['beforeGeometry'])) < .001,
             'Editor input does not follow the actual widest safe label band')
        after = sample(attempt.get('after'), f'editor-rail-drag-{i}')
        need(type(attempt.get('started')) in (int, float) and type(attempt.get('finished')) in (int, float) and
             finished <= attempt['started'] <= attempt['after']['captureStarted'] <= attempt['after']['captureFinished'] <= attempt['finished'] and
             after['controls'][2]['buttonFrame']['x'] != previous['controls'][2]['buttonFrame']['x'],
             'Native editor input ordering/progress missing')
        previous, finished = after, attempt['finished']
    compare_geometry(previous, final)
    need(finished <= proof['final']['captureStarted'], 'Final editor acquisition preceded the real scroll')
    def state_at(checkpoint):
        matches = [(i, r['state']) for i, r in enumerate(observations) if r.get('checkpoint') == checkpoint]
        need(matches, 'Actual editor inventory/selection checkpoint absent: ' + checkpoint)
        return matches[-1]
    initial_index, initial = state_at('l10n-initial-library')
    assets = [a for a in initial.get('inventory', []) if a.get('filename') == 'CA_30_pretty_08.jpg']
    need(len(assets) == 1 and type(assets[0].get('id')) is str and assets[0]['id'] and
         assets[0].get('isScreenshot') is False and assets[0].get('isVideo') is False,
         'Required editor photo must be independently bound to actual initial PhotoKit inventory')
    asset_id = assets[0]['id']
    selection_index, selected = state_at('editor-original-selected')
    selection = selected.get('selection', {})
    need(initial_index < selection_index and selection.get('assetIDs') == [asset_id] and
         selection.get('sourceFiles') == ['CA_30_pretty_08.jpg'] and selection.get('page') == 'concept-a-editor',
         'Actual editor selection does not match the expected fixture photo')
    editors = []
    for field, checkpoint in [('editorBefore', 'l10n-editor-rail-before'), ('editorAfter', 'l10n-editor-rail-after')]:
        need(proof.get('beforeCheckpoint' if field == 'editorBefore' else 'afterCheckpoint') == checkpoint, 'Editor checkpoint identity')
        matches = [(i, r['state']['editorV4']) for i, r in enumerate(observations) if r.get('checkpoint') == checkpoint]
        need(matches, 'Actual editor observer checkpoint missing')
        index, editor = matches[-1]
        need(selection_index < index and editor.get('assetID') == asset_id and
             editor.get('modelLoadState') == editor.get('loadState') == 'ready' and editor.get('tool') == 'filter' and
             all(editor.get(k) is True for k in ('originalReady', 'previewReady', 'previewAssigned', 'publicationMatchesRequest')) and
             all(editor.get(k) is False for k in ('rendering', 'previewRendering', 'dirty', 'comparing', 'publishedIsIdentity')) and
             editor.get('errors') == [] and editor.get('publicationOrigin') == 'renderAssignment' and
             editor.get('publishedFilter') == 'warm' and type(editor.get('publishedFilterStrength')) in (int, float) and editor['publishedFilterStrength'] == 1 and
             editor.get('requestedRecipeHash') == editor.get('publishedRecipeHash') and
             type(editor.get('renderGeneration')) is int and editor['renderGeneration'] > 0 and
             editor['renderGeneration'] == editor.get('publishedRenderGeneration') and
             equal(proof.get(field), {k: editor[k] for k in CORE}), 'Actual unchanged Warm publication not proven')
        editors.append((index, proof[field]))
    need(editors[0][0] < editors[1][0] and equal(editors[0][1], editors[1][1]), 'Editor asset/recipe/generation/assigned pixels changed')
    need(equal(before['stage'], final['stage']), 'Actual editor stage changed during rail scroll')
    stage = final['stage']; box = (round(stage['x'] * 3), round(stage['y'] * 3),
        round((stage['x'] + stage['width']) * 3), round((stage['y'] + stage['height']) * 3))
    with Image.open(file(proof['before']['file'])) as a, Image.open(file(source)) as b:
        need(a.convert('RGB').crop(box).tobytes() == b.convert('RGB').crop(box).tobytes(),
             'Actual protected editor photo-stage pixels changed')
    return {'status': 'PASS', 'receipt_sha256': sha(file('localized-editor-rail.json')),
            'source_sha256': sha(file(source)), 'source_ax_sha256': sha(file(source_ax)),
            'real_scrolls': len(attempts), 'whole_labels': len(NAMES), 'visual_approval': 'NOT RUN'}
