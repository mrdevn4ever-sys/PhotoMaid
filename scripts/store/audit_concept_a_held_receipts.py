#!/usr/bin/env python3
"""Independent held-input readback; no collector/renderer imports or UI writes.

Read the immutable native observation array, actual action receipts and their
post-release PNG/AX. One decision is not one event: standard Later persists a
separate schedule event in the unchanged product path. This verifier does not
convert a failed workflow or unreviewed pixels into native/final acceptance.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
from pathlib import Path
import re

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'PhotoMaid/Resources/Localizable.xcstrings'


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def equal_json(a, b):
    return json.dumps(a, sort_keys=True, separators=(',', ':'), allow_nan=False) == json.dumps(
        b, sort_keys=True, separators=(',', ':'), allow_nan=False)


def source_file(root, relative):
    path = root / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root.resolve()),
            'Actual bound held evidence file missing or unsafe: ' + relative)
    return path


def object_file(root, relative):
    value = json.loads(source_file(root, relative).read_text(encoding='utf-8'))
    require(type(value) is dict, 'Native held receipt must be an object')
    return value


def attribute(line, key):
    m = re.search(r'\b' + re.escape(key) + r''':\s*(['"])((?:\\.|(?!\1).)*)\1''', line)
    return re.sub(r'\\(.)', r'\1', m[2]) if m else None


def rectangle(line):
    match = re.search(r'\{\{([^,{}]+),([^{}]+)\},\s*\{([^,{}]+),([^{}]+)\}\}', line)
    require(match is not None, 'Actual native held AX frame is absent')
    try:
        x, y, width, height = map(float, match.groups())
    except ValueError:
        raise ValueError('Actual native held AX frame is not numeric') from None
    require(all(math.isfinite(n) for n in (x, y, width, height)) and width > 0 and height > 0,
            'Actual native held AX frame is empty or nonfinite')
    return x, y, x + width, y + height


def position_from_saved_ax(path, language, catalog):
    tree = path.read_text(encoding='utf-8').split('Path to element:', 1)[0]
    leaves = [line for line in tree.splitlines() if line.lstrip().startswith('StaticText,') and
              attribute(line, 'identifier') == 'feed.position']
    windows = [line for line in tree.splitlines() if line.lstrip().startswith('Window (Main),') and
               attribute(line, 'identifier') == 'store.capture.concept-a-feed']
    require(len(leaves) == len(windows) == 1, 'Unique actual held position/window required')
    box, viewport = rectangle(leaves[0]), rectangle(windows[0])
    require(viewport == (0, 0, 402, 874) and 0 <= box[0] < box[2] <= 402 and 0 <= box[1] < box[3] <= 874,
            'Whole native held position must be inside the actual viewport')
    label = attribute(leaves[0], 'label')
    require(type(label) is str, 'Actual native held position label absent')
    numbers = re.findall(r'\d+', label)
    require(len(numbers) == 2, 'Native held position needs both actual numbers')
    fmt = catalog['strings']['feed_position']['localizations'][language]['stringUnit']['value']
    require(type(fmt) is str and '%1$' in fmt and '%2$' in fmt, 'Shipped numbered position template absent')
    ordered = list(map(int, numbers))
    return tuple(reversed(ordered)) if fmt.index('%2$') < fmt.index('%1$') else tuple(ordered)


def final_checkpoint(observations, name):
    matches = [(i, row['state']) for i, row in enumerate(observations) if row['checkpoint'] == name]
    require(bool(matches), 'Actual final held checkpoint absent: ' + name)
    return matches[-1]


def decision_rows(state):
    rows = state.get('decisions')
    require(type(rows) is list and all(type(row) is dict and type(row.get('id')) is str and row['id'] and
            type(row.get('revision')) is int and row['revision'] > 0 for row in rows),
            'Actual native held decision rows/revisions invalid')
    require(len(rows) == len({row['id'] for row in rows}), 'Duplicate native held decision row')
    return {row['id']: row for row in rows}


def transition(before, after, direction):
    require(direction in ('left', 'right') and type(before) is dict and type(after) is dict,
            'Actual physical Trash/Later transition required')
    delta = {'left': 1, 'right': 2}[direction]
    n, m = before.get('eventCount'), after.get('eventCount')
    require(type(n) is int and type(m) is int and n >= 0 and m == n + delta,
            'Exact native action-specific held event delta required')
    selection = before.get('selection')
    first, last = before.get('feedV4'), after.get('feedV4')
    require(type(selection) is dict and equal_json(selection, after.get('selection')) and
            type(first) is dict and type(last) is dict, 'Native held selection changed or feed absent')
    ids, asset = selection.get('assetIDs'), first.get('assetID')
    require(type(ids) is list and all(type(x) is str and x for x in ids) and len(ids) == len(set(ids)) and
            type(asset) is str and asset in ids, 'Unique native held asset selection required')
    i = ids.index(asset)
    require(i + 1 < len(ids) and last.get('assetID') == ids[i + 1], 'Native held successor must be adjacent')
    require(all(f.get('loadState') == 'ready' and f.get('isCommitting') is False for f in (first, last)),
            'Native held feed must be ready and not committing before and after input')
    old, new = decision_rows(before), decision_rows(after)
    require(asset not in old and set(new) == set(old) | {asset} and
            all(equal_json(row, new[key]) for key, row in old.items()),
            'Native held input needs exactly one new row and unchanged prior rows')
    row = new[asset]
    disposition = {'left': 'markedForCleanup', 'right': 'later'}[direction]
    expected = {'id': asset, 'disposition': disposition, 'revision': delta}
    if direction == 'right':
        due = before.get('twoDaysDueDay')
        require(type(due) is str and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', due),
                'Observed standard Later due day absent')
        datetime.date.fromisoformat(due)
        expected['dueDay'] = due
    require(equal_json(row, expected), 'Native held decision action/revision/due date differs')
    return {'assetID': asset, 'nextAssetID': ids[i + 1], 'expectedDisposition': disposition,
            'expectedEventDelta': delta, 'beforeEvents': n, 'afterEvents': m,
            'beforeIndex': i + 1, 'afterIndex': i + 2}


def audit(root, language, provenance, *, catalog_path=CATALOG):
    root = Path(root)
    gate = provenance.get('gates', {}).get('actual_photokit', {})
    require(type(gate) is dict and gate.get('status') == 'PASS', 'Bound native PhotoKit gate missing')
    path = source_file(root, 'concept-a-evidence.json')
    require(gate.get('native_observation_sha256') == digest(path), 'Native held observation hash differs')
    observations = json.loads(path.read_text(encoding='utf-8'))
    require(type(observations) is list and observations and all(type(row) is dict and
            type(row.get('checkpoint')) is str and row['checkpoint'] and type(row.get('state')) is dict
            for row in observations), 'Native held observations must be a nonempty checkpoint/state array')
    catalog = json.loads(Path(catalog_path).read_text(encoding='utf-8'))
    results = []
    for basename, direction in (('concept-a-l10n-swipe', 'left'), ('concept-a-l10n-later-swipe', 'right')):
        before_name, after_name = basename + '-before-held', basename + '-post-release'
        a, before = final_checkpoint(observations, before_name)
        b, after = final_checkpoint(observations, after_name)
        require(a < b, 'Native held checkpoint order differs')
        derived = transition(before, after, direction)
        require(all(state['feedV4'].get('gesturePhase') == 'idle' and
                    state['feedV4'].get('gestureSuspended') is False for state in (before, after)),
                'Native held gesture must be idle and unsuspended before and after input')
        relative = basename + '-post-release.json'
        receipt = object_file(root, relative)
        expected = {'schema': 2, 'status': 'PASS', 'phase': 'post-release', 'direction': direction,
                    'beforeCheckpoint': before_name, 'afterCheckpoint': after_name,
                    'before': before, 'after': after, **derived}
        require(all(key in receipt and equal_json(receipt[key], value) for key, value in expected.items()),
                'Native held receipt differs from independently derived final observations')
        png = 'stills/' + after_name + '.png'
        require(receipt.get('afterStill') == png, 'Actual held post-release file binding changed')
        png_path = source_file(root, png)
        ax_path = source_file(root, png.removesuffix('.png') + '.txt')
        with Image.open(png_path) as image:
            image.load()
            require(image.format == 'PNG' and image.size == (1206, 2622) and image.mode in ('RGB', 'RGBA') and
                    image.convert('RGBA').getchannel('A').getextrema() == (255, 255),
                    'Native held post-release pixels must be real opaque full-size PNG')
        require(position_from_saved_ax(ax_path, language, catalog) ==
                (derived['afterIndex'], len(before['selection']['assetIDs'])),
                'Saved native held position did not advance exactly once')
        results.append({**derived, 'status': 'PASS', 'receipt_sha256': digest(source_file(root, relative)),
                        'after_png_sha256': digest(png_path), 'after_ax_sha256': digest(ax_path)})
    require(equal_json(gate.get('held_gesture_readbacks'), results),
            'Native held receipt, image or AX hashes differ from canonical provenance')
    return results
