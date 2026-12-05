#!/usr/bin/env python
"""Concept A r5: hash-bound native UI -> 50 separate Store-locale previews.

Usage (after the native capture shards arrive)::

  python scripts/store/render_concept_a_localized_1320.py \
    --source-root F:/.../l10n-native-roots --output F:/.../concept-a-r5-localized

The source root has one directory per shipped UI language (45), not per Store
region. Each contains a PASS capture_provenance.json and separately SHA-bound
store-locale-provenance/<StoreCode>.json aliases. A native capture must bind
all TEN full screens plus TWO extra genuine detail screens (large-files/trash).
The current collector's ten-screen contract alone is deliberately insufficient:
the collector must also hash-verify/record the two extra scenes as detail_screens
(or include all twelve in screens) before any preview can be produced.

No final Store approval is implied: native system dialog, source/final visual QA,
search-scale review, H2 and App Store Connect remain independent gates. This
renderer never substitutes en-US native UI for a translation or flips gestures.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from PIL import Image, ImageCms, ImageDraw, ImageOps

import audit_concept_a_locale_copy as copy_gate
import concept_a_locales as locale_map
import locale_text_hb as hb
import render_concept_a_1320 as base
import concept_a_3b_contract as three_b

ROOT = Path(__file__).resolve().parents[2]
MASTER = ROOT / 'app-store/concepts/A/r5-copy-en.json'
BUNDLE = ROOT / 'app-store/concepts/A/locales/r5-copy-50.json'
FONT_MANIFEST = ROOT / 'app-store/concepts/A/fonts/manifest.json'
SIZE = (1320, 2868)
PHONE = (180, 700, 1140, 2787)
HEAD = (96, 255, 1224, 495)
SUB = (96, 528, 1224, 655)
ENGLISH3 = ROOT / 'app-store/concepts/A/r5/en-US/03-confirm-delete.png'
ENGLISH3_BINDING = ROOT / 'app-store/concepts/A/locales/r5-english3-binding.json'
# Reuse the accepted explicit profile, not a clock-dependent new ICC header.
with Image.open(ENGLISH3) as _accepted:
    SRGB_ICC = _accepted.info['icc_profile']
SHA = re.compile(r'[0-9a-f]{64}\Z')
COMMIT = re.compile(r'[0-9a-f]{40}\Z')
POSITIVE = re.compile(r'[1-9][0-9]*\Z')
FORBIDDEN = copy_gate.FORBIDDEN
# Only the screenshot filename changes. The accepted r5 geometry, order, crop
# rectangles and marketing text are read from the immutable English master.
NATIVE_NAMES = {
    'concept-a-swipe.png': 'concept-a-swipe.png',
    'concept-a-large-files.png': 'concept-a-large-files.png',
    'concept-a-duplicates.png': 'concept-a-duplicates.png',
    'concept-a-trash.png': 'concept-a-trash.png',
    'concept-a-delete-confirm.png': 'concept-a-delete-confirm.png',
    'concept-a-vault.png': 'concept-a-vault.png',
    'concept-a-later.png': 'concept-a-later.png',
    'concept-a-v4-months.png': 'concept-a-v4-months.png',
    'concept-a-v4-smart-review.png': 'concept-a-v4-smart-review.png',
    'concept-a-collage.png': 'concept-a-collage.png',
    'concept-a-editor.png': 'concept-a-editor.png',
    'concept-a-games.png': 'concept-a-games.png',
}
EXTRA = {'screenshots/concept-a-large-files.png', 'screenshots/concept-a-trash.png'}
BRANCH = 'hermes/store-concept-a-en'
TEST = 'AppStoreCaptureTests/test09ConceptALocalizedStoreScreenshots'


def need(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def sha(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def bound_file(root: Path, relative: str) -> Path:
    need(type(relative) is str and relative and not Path(relative).is_absolute() and
         '..' not in Path(relative).parts and '\\' not in relative,
         'Unsafe native relative file path')
    path = root / relative
    need(path.resolve().is_relative_to(root.resolve()) and path.is_file() and not path.is_symlink(),
         'Missing or redirected native file: ' + relative)
    return path


def checked_json(path: Path) -> dict:
    def unique_object(pairs):
        result = {}
        for key, item in pairs:
            need(key not in result, 'Duplicate JSON object key: ' + key)
            result[key] = item
        return result

    def reject_constant(token):
        raise ValueError('Non-JSON numeric constant: ' + token)

    value = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object,
                       parse_constant=reject_constant)
    need(type(value) is dict, 'Expected JSON object: ' + str(path))
    return value


def master_contract() -> tuple[dict, dict, set[str]]:
    design, bundle = checked_json(MASTER), checked_json(BUNDLE)
    need(design.get('schema') == 2 and design.get('locale') == 'en-US' and
         design.get('language') == 'en' and design.get('canvas') == list(SIZE) and
         design.get('phone_box') == list(PHONE) and design.get('phone_corner_radius') == 94 and
         design.get('text_edge') == 96 and design.get('headline_top') == 255 and
         design.get('subtitle_top') == 528, 'Approved r5 geometry/master changed')
    slots = design['slots']
    need(len(slots) == 10 and len({s['file'] for s in slots}) == 10 and
         all(s['file'].startswith(f'{i:02}-') for i, s in enumerate(slots, 1)),
         'Approved master must have ten ordered, distinct slots')
    source_names = {s['source'] for s in slots}
    for slot in slots:
        for detail in slot.get('details', []):
            source_names.add(detail['source'])
    need(len(source_names) == 12 and set(source_names) <= set(NATIVE_NAMES),
         'The r5 master must use twelve distinct native scenes')
    required = {'screenshots/' + NATIVE_NAMES[name] for name in source_names}
    need(len(required) == 12 and EXTRA <= required, 'Localized mapping collapsed native detail scenes')
    need(bundle.get('source_master') == MASTER.name and bundle.get('schema') == 1,
         'Copy bundle/master binding changed')
    return design, bundle, required


def checked_image(path: Path, expected: tuple[int, int], branding: bool = False) -> None:
    with Image.open(path) as image:
        image.load()
        need(image.format == 'PNG' and image.size == expected and
             (image.mode == 'RGBA' if branding else image.mode in ('RGB', 'RGBA')),
             'Wrong native PNG format/mode/dimensions: ' + str(path))
        alpha = image.getchannel('A') if 'A' in image.getbands() else None
        need((alpha is not None and alpha.getextrema()[0] < 255) if branding else
             (alpha is None or alpha.getextrema() == (255, 255)),
             'Native screenshot alpha or wordmark transparency changed: ' + str(path))


def validate_native_file(root: Path, relative: str, row: dict,
                         expected_size: tuple[int, int] = (1206, 2622), branding: bool = False) -> dict:
    need(type(row) is dict and row.get('file') == relative and
         type(row.get('sha256')) is str and SHA.fullmatch(row['sha256']) is not None,
         'Native source record missing/invalid: ' + relative)
    path = bound_file(root, relative)
    digest = sha(path)
    need(digest == row['sha256'], 'Native source hash mismatch: ' + relative)
    checked_image(path, expected_size, branding)
    if not branding:
        need((row.get('width'), row.get('height')) == expected_size and
             row.get('mode') in ('RGB', 'RGBA'), 'Native dimensions/mode not recorded: ' + relative)
    return {'file': relative, 'sha256': digest, 'bytes': path.stat().st_size,
            'width': expected_size[0], 'height': expected_size[1]}


def validate_locale_binding(store: str, provenance: dict, alias: dict,
                            provenance_sha: str) -> dict:
    target = locale_map.resolve(store)
    native = provenance.get('locale')
    run = provenance.get('run')
    need(provenance.get('schema_version') == 3 and provenance.get('status') == 'PASS' and
         provenance.get('scene') == three_b.SCENE and
         provenance.get('errors') == [] and type(native) is dict and type(run) is dict,
         'Exact localized native collector PASS required')
    representative = native.get('store_locale')
    need(representative in locale_map.LOCALES and native == locale_map.resolve(representative) and
         native['language'] == target['language'] and
         run.get('language') == native['language'] and run.get('store_locale') == representative and
         run.get('region') == native['region'] and run.get('apple_locale') == native['apple_locale'],
         'English/cross-language or incorrectly relabeled native capture rejected')
    commit, run_id, attempt = run.get('commit'), run.get('run_id'), run.get('run_attempt')
    need(type(commit) is str and COMMIT.fullmatch(commit) is not None and
         type(run_id) is str and POSITIVE.fullmatch(run_id) is not None and
         type(attempt) is str and POSITIVE.fullmatch(attempt) is not None and
         run.get('branch') == BRANCH and
         run.get('workflow_url', '').endswith(f'/actions/runs/{run_id}/attempts/{attempt}') and
         type(run.get('store_locales')) is list and store in run['store_locales'] and
         len(run['store_locales']) == len(set(run['store_locales'])) and
         all(locale_map.resolve(s)['language'] == native['language'] for s in run['store_locales']),
         'Native branch/commit/run/attempt or language aliases not pinned')
    need(type(provenance_sha) is str and SHA.fullmatch(provenance_sha) is not None and
         alias.get('schema') == 1 and alias.get('store_locale') == store and
         alias.get('ui_language') == target['language'] and
         alias.get('store_region') == target['region'] and
         alias.get('capture_store_locale') == representative and
         alias.get('capture_region') == native['region'] and
         alias.get('capture_apple_locale') == native['apple_locale'] and
         alias.get('same_native_region') is (target['region'] == native['region']) and
         alias.get('native_provenance_sha256') == provenance_sha and
         alias.get('native_capture_status') == 'PASS' and
         alias.get('run_id') == run_id and alias.get('run_attempt') == attempt and
         alias.get('capture_commit') == commit and
         alias.get('image3_variant') == three_b.variant(target['language']) and
         alias.get('native_sources_sha256') == {r['file']: r['sha256'] for r in provenance.get('screens', [])} and
         str(alias.get('marketing_copy_status', '')).startswith('NOT RUN'),
         'Store alias not bound to the exact same-language native capture bytes')
    need(provenance.get('native_xctest') ==
         {'status': 'PASS', 'test': TEST, 'passed': 1, 'failed': 0, 'skipped': 0},
         'Exactly one passing unskipped localized native test09 required')
    for gate in ('fixture', 'native_xctest', 'actual_photokit', 'source_pixels',
                 'approved_scene_states', 'native_settings', 'ui_localization', 'app_and_device', 'image3_variant', 'editor_rail'):
        need(provenance.get('gates', {}).get(gate, {}).get('status') == 'PASS',
             'Native capture gate not PASS: ' + gate)
    need(provenance['gates'].get('run_pins', {}).get('commit') == commit and
         provenance['gates']['run_pins'].get('run_attempt') == attempt,
         'Native runner pin gate differs from capture binding')
    need(provenance.get('image3_variant') == three_b.variant(target['language']) and
         provenance['gates']['image3_variant'].get('variant') == three_b.variant(target['language']) and
         provenance.get('visual_qa') == 'NOT RUN' and
         str(provenance.get('native_dialog_language_and_appearance', '')).startswith(
             'NOT RUN' if target['language'] == 'en' else 'NOT APPLICABLE'),
         'Unreviewed native dialog/visual gate must not be claimed as PASS')
    return {'language': target['language'], 'representative': representative,
            'commit': commit, 'branch': BRANCH, 'run_id': run_id, 'run_attempt': attempt}


def preflight(source_root: Path, stores: list[str]) -> tuple[dict, dict, list[dict]]:
    locale_map.validate()
    design, bundle, required = master_contract()
    copy_gate.audit(BUNDLE)  # all 500 text fits/forbidden-lexeme/font checks, not a subset
    need(bool(stores) and len(stores) == len(set(stores)) and all(s in bundle['locales'] for s in stores),
         'Empty, noncanonical or duplicate Store-locale selection')
    full = len(stores) == 50
    need(not full or set(stores) == set(locale_map.LOCALES), 'Complete render must select all 50')
    if full:
        need(len({bundle['locales'][s]['language'] for s in stores}) == 45,
             'Full run needs 45 different native UI languages')
    bindings = []
    for store in stores:
        language = locale_map.resolve(store)['language']
        root = source_root / language
        need(root.is_dir() and root.resolve().is_relative_to(source_root.resolve()),
             'Own-language native capture root missing: ' + language)
        native_path = bound_file(root, 'capture_provenance.json')
        provenance = checked_json(native_path)
        native_sha = sha(native_path)
        alias_path = bound_file(root, f'store-locale-provenance/{store}.json')
        alias = checked_json(alias_path)
        pins = validate_locale_binding(store, provenance, alias, native_sha)
        store_required = {'screenshots/' + name + '.png' for name in three_b.screens(language)}
        screen_rows = provenance.get('screens', []) + provenance.get('detail_screens', [])
        need(type(provenance.get('screens')) is list and
             type(provenance.get('detail_screens', [])) is list and
             len(screen_rows) == 12 and
             {row.get('file') for row in screen_rows} == store_required,
             'All twelve hash-bound native sources (including two detail scenes) required')
        verified = {row['file']: validate_native_file(root, row['file'], row)
                    for row in screen_rows}
        need(all(r.get('run_id') == pins['run_id'] and r.get('run_attempt') == pins['run_attempt'] and
                 r.get('capture_commit') == pins['commit'] and r.get('capture_language') == language for r in screen_rows),
             'Every native source must bind this exact run/attempt/commit/language')
        three_b.duplicate_sources(screen_rows, language)
        image3 = three_b.validate(root, locale_map.resolve(pins['representative']),
            checked_json(ROOT / 'PhotoMaid/Resources/Localizable.xcstrings')['strings']) if language != 'en' else None
        if image3 is not None:
            need(provenance['gates']['image3_variant'] == image3,
                 'Native 3b collector and renderer disagree on exact source/text/no-dialog proof')
        reviews = checked_source_review(root, pins, verified)
        logo = provenance.get('native_dial_logo')
        need(type(logo) is dict, 'Native dial/wordmark absent')
        logo_row = validate_native_file(root, 'branding/native-wordmark.png', logo,
                                        expected_size=_brand_size(root, logo), branding=True)
        need(provenance['gates']['source_pixels'].get('native_wordmark_sha256') == logo_row['sha256'],
             'Native logo gate hash differs from exported branding')
        binding_path = bound_file(root, 'store-locale-binding.json')
        need(sha(binding_path) == provenance['run'].get('store_locale_binding_sha256'),
             'Original captured Store-region binding changed')
        binding = checked_json(binding_path)
        need(binding.get('store_locales') == provenance['run']['store_locales'] and
             binding.get('native_capture_store_locale') == pins['representative'] and
             binding.get('requested_store_regions', {}).get(store) == locale_map.resolve(store)['region'],
             'Native alias registry differs from runner')
        slot_copy = bundle['locales'][store]
        need(slot_copy['language'] == language and
             slot_copy['rtl'] is (language in locale_map.RTL) and
             [s['file'] for s in slot_copy['slots']] == [s['file'] for s in design['slots']],
             'Wrong target-language marketing-copy binding')
        bindings.append({'store_locale': store, 'root': root, 'pins': pins,
                         'provenance_sha256': native_sha, 'alias_sha256': sha(alias_path),
                         'native_inputs': verified, 'wordmark': logo_row, 'image3': image3,
                         'review_bindings': reviews})
    # Pixel-identical screens across different UI languages are a suspicious
    # substitution even when aliases legitimately share a single language root.
    by_language = {}
    for b in bindings:
        by_language.setdefault(b['pins']['language'], b)
    for relative in required - {'screenshots/concept-a-delete-confirm.png'}:
        hashes = [b['native_inputs'][relative]['sha256'] for b in by_language.values()]
        need(len(hashes) == len(set(hashes)), 'Cross-language native UI PNG reused: ' + relative)
    return design, bundle, bindings


def checked_source_review(root: Path, pins: dict, verified: dict) -> dict:
    attempt = checked_json(bound_file(root, 'native-run-attempt.json'))
    jobs = checked_json(bound_file(root, 'native-run-jobs.json'))
    need(type(attempt.get('id')) is int and str(attempt['id']) == pins['run_id'] and
         type(attempt.get('run_attempt')) is int and str(attempt['run_attempt']) == pins['run_attempt'] and
         attempt.get('head_sha') == pins['commit'] and attempt.get('head_branch') == BRANCH and
         attempt.get('event') == 'workflow_dispatch' and attempt.get('status') == 'completed' and
         attempt.get('conclusion') == 'success' and attempt.get('path') == '.github/workflows/app-store-refresh.yml',
         'Exact successful native run/attempt API response required; later reruns cannot certify these sources')
    rows = jobs.get('jobs')
    need(type(rows) is list and rows and type(jobs.get('total_count')) is int and
         jobs['total_count'] == len(rows), 'Complete exact-attempt native job inventory required')
    job_ids = set()
    for job in rows:
        need(type(job) is dict and type(job.get('id')) is int and job['id'] > 0 and job['id'] not in job_ids,
             'Every native job needs a unique positive API integer ID')
        job_ids.add(job['id'])
        need(type(job.get('run_id')) is int and str(job['run_id']) == pins['run_id'] and
             type(job.get('run_attempt')) is int and job['run_attempt'] > 0 and
             str(job['run_attempt']) == pins['run_attempt'] and job.get('head_sha') == pins['commit'] and
             job.get('status') == 'completed' and job.get('conclusion') in ('success', 'skipped') and
             type(job.get('name')) is str, 'Native job identity, attempt or terminal result differs')
    capture = [j for j in rows if j['name'].startswith('Native shard ')]
    need(bool(capture), 'Native capture job is absent')
    for job in capture:
        steps = job.get('steps')
        need(job['conclusion'] == 'success' and type(job.get('runner_name')) is str and
             bool(job['runner_name'].strip()) and type(steps) is list and steps and
             all(type(step) is dict and step.get('status') == 'completed' for step in steps),
             'Native capture/build execution is not proved by runner acquisition or a workflow badge')
        executed = [step for step in steps if step.get('name') ==
                    'Select stable Xcode; build once, then sequentially reboot and capture each language']
        need(len(executed) == 1 and executed[0].get('conclusion') == 'success',
             'Exactly one successfully executed native capture/build step required')
    review = checked_json(bound_file(root, 'source-visual-review.json'))
    need(type(review.get('schema')) is int and review['schema'] == 2 and review.get('status') == 'PASS' and
         all(review.get(key) == pins[key] for key in ('run_id', 'run_attempt', 'commit')) and
         review.get('image3_variant') == three_b.variant(pins['language']) and
         review.get('source_sha256') == {key: row['sha256'] for key, row in verified.items()} and
         review.get('method') == 'actual native pixels and saved AX reviewed; no generated UI',
         'Every native source needs hash-bound actual pixel/AX review before Store rendering')
    # Twelve individually reviewed source ROLES, not twelve arbitrary values.
    need(review.get('ui_language') == pins.get('language') and
         type(review.get('reviewer')) is str and bool(review['reviewer'].strip()) and
         type(review.get('reviewed_at')) is str,
         'Source review must identify the actual UI language, reviewer and time')
    reviewed_at = datetime.datetime.fromisoformat(review['reviewed_at'])
    need(reviewed_at.tzinfo is not None, 'Source review time must include its timezone')
    findings = review.get('findings')
    need(type(findings) is list and len(findings) == len(verified) == 12,
         'Exactly twelve typed source-role review records required')
    seen = set()
    for finding in findings:
        need(type(finding) is dict, 'Every native review finding must be a typed object')
        name = finding.get('file')
        need(type(name) is str and name in verified and name not in seen,
             'Native review role must be known, unique and exactly covered')
        seen.add(name)
        need(finding.get('source_sha256') == verified[name]['sha256'] and
             sha(bound_file(root, name)) == finding['source_sha256'],
             'Reviewed native PNG hash differs from this actual source')
        ax_name = str(Path(name).with_suffix('.txt')).replace('\\', '/')
        need(finding.get('ax_file') == ax_name and
             type(finding.get('ax_sha256')) is str and
             sha(bound_file(root, ax_name)) == finding['ax_sha256'],
             'Review must bind the exact same-role saved native AX bytes')
        need(all(finding.get(gate) == 'PASS' for gate in (
             'full_size', 'search_size', 'native_language', 'layout', 'nested_media', 'visible_copy')),
             'Each native role needs actual full/search, language, layout, media and copy PASS')
        need(all(type(finding.get(note)) is str and len(finding[note].strip()) >= 20
                 for note in ('full_size_notes', 'search_size_notes')),
             'Full and search size inspections require individual substantive notes')
    need(seen == set(verified), 'Native review does not cover the exact twelve-role inventory')
    return {name: sha(root / name) for name in
            ('native-run-attempt.json', 'native-run-jobs.json', 'source-visual-review.json')}


def _brand_size(root: Path, row: dict) -> tuple[int, int]:
    path = bound_file(root, row['file'])
    with Image.open(path) as image:
        image.load()
        need(image.format == 'PNG', 'Native logo must be PNG')
        return image.size


def image_srgb(path: Path, *, alpha: bool = False) -> Image.Image:
    with Image.open(path) as opened:
        opened.load()
        image = ImageOps.exif_transpose(opened)
        icc = image.info.get('icc_profile')
        if icc:
            image = ImageCms.profileToProfile(image, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                               ImageCms.createProfile('sRGB'),
                                               outputMode='RGBA' if alpha else 'RGB')
        return image.convert('RGBA' if alpha else 'RGB')


def draw_wordmark(canvas: Image.Image, path: Path, rtl: bool) -> dict:
    image = image_srgb(path, alpha=True)
    bounds = image.getchannel('A').getbbox()
    need(bounds is not None, 'Native wordmark has no alpha ink')
    crop = image.crop(bounds)
    width = 500
    height = round(crop.height * width / crop.width)
    need(width <= crop.width and height <= crop.height and 56 + height < 255,
         'Native logo must fit without enlargement/headline collision')
    logo = crop.resize((width, height), Image.Resampling.LANCZOS)
    ink = logo.getchannel('A').getbbox()
    need(ink is not None, 'Empty resized logo')
    left = (1224 - ink[2]) if rtl else (96 - ink[0])
    need(left >= 0 and left + width <= SIZE[0], 'Native wordmark escaped canvas')
    canvas.paste(logo, (left, 56), logo)
    return {'native_alpha_crop': list(bounds), 'target_box': [left, 56, left + width, 56 + height],
            'optical_edge': 1224 if rtl else 96, 'scale': width / crop.width}


def append_detail(canvas: Image.Image, root: Path, detail: dict) -> dict:
    relative = 'screenshots/' + (detail['source'] if detail['source'] == 'concept-a-trash-detail.png' else NATIVE_NAMES[detail['source']])
    original = image_srgb(root / relative)
    crop, box = tuple(detail['crop']), tuple(detail['box'])
    need(0 <= crop[0] < crop[2] <= original.width and 0 <= crop[1] < crop[3] <= original.height,
         'Native detail crop outside source: ' + relative)
    image = original.crop(crop)
    need((box[2] - box[0]) <= image.width and (box[3] - box[1]) <= image.height,
         'Native detail must not be upscaled')
    # The actual iOS alert remains a literal native crop. Do not construct or
    # paint a panel from English-only corner heuristics in a different locale.
    base.paste_rounded(canvas, image, box, 26, shadow=True,
                       border=0 if detail.get('system_dialog') else 5)
    return {'source': relative, 'source_sha256': sha(root / relative),
            'native_crop': list(crop), 'target_box': list(box),
            'native_dialog_cutout': False, 'system_dialog': bool(detail.get('system_dialog'))}


def make_strip(folder: Path, files: list[str], width: int) -> Image.Image:
    gap = 12
    height = round(width * SIZE[1] / SIZE[0])
    strip = Image.new('RGB', (gap + (width + gap) * len(files), height + 2 * gap), (243, 248, 252))
    for index, name in enumerate(files):
        with Image.open(folder / name) as png:
            png.load()
            tile = png.resize((width, height), Image.Resampling.LANCZOS)
            strip.paste(tile, (gap + index * (width + gap), gap))
    return strip


def contact_sheet(output: Path, stores: list[str]) -> dict:
    # Three actual search-order PNGs per locale; labels distinguish variants
    # whose native UI language is shared but whose approved marketing copy is not.
    columns, cell_w, cell_h = 5, 420, 280
    rows = (len(stores) + columns - 1) // columns
    sheet = Image.new('RGB', (columns * cell_w, rows * cell_h), (243, 248, 252))
    for index, store in enumerate(stores):
        x, y = (index % columns) * cell_w, (index // columns) * cell_h
        ImageDraw.Draw(sheet).text((x + 12, y + 5), store + '  |  ' + locale_map.resolve(store)['language'],
                                   fill=(28, 25, 22))
        names = [s['file'] for s in json.loads((output / store / 'preview-manifest.json').read_text(encoding='utf-8'))['outputs'][:3]]
        for col, name in enumerate(names):
            with Image.open(output / store / name) as png:
                png.load()
                tile = png.resize((105, round(105 * SIZE[1] / SIZE[0])), Image.Resampling.LANCZOS)
                sheet.paste(tile, (x + 12 + col * 132, y + 37))
    name = '00-locale-contact-sheet.jpg'
    sheet.save(output / name, quality=93, subsampling=0, progressive=False)
    return {'file': name, 'sha256': sha(output / name), 'store_locale_count': len(stores),
            'columns': columns, 'rows': rows, 'cell': [cell_w, cell_h],
            'scope': 'first-three genuine final PNG tiles per selected Store locale; NOT visual approval'}


def render(source_root: Path, output: Path, stores: list[str]) -> dict:
    source_root, output = source_root.resolve(), output.resolve()
    need(not output.exists() and not output.is_relative_to(ROOT) and
         not output.is_relative_to(source_root) and not source_root.is_relative_to(output),
         'Choose a NEW output outside the repository and native capture roots')
    design, bundle, bindings = preflight(source_root, stores)  # no outputs on FAIL
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.concept-a-localized-', dir=output.parent))
    try:
        result = []
        for b in bindings:
            store, root = b['store_locale'], b['root']
            item = bundle['locales'][store]
            rtl = item['rtl']
            folder = stage / store
            folder.mkdir()
            rendered = []
            for position, (slot, translated) in enumerate(zip(design['slots'], item['slots']), 1):
                relative = 'screenshots/' + NATIVE_NAMES[slot['source']]
                need(sha(root / relative) == b['native_inputs'][relative]['sha256'],
                     'Native source changed during render: ' + relative)
                canvas = base.gradient()
                logo = draw_wordmark(canvas, root / 'branding/native-wordmark.png', rtl)
                lines = translated['headline_lines']
                heading = hb.render_localized_text(canvas, ' '.join(lines), store, HEAD, 110, 42,
                                                   role='headline', forced_lines=lines)
                caption = hb.render_localized_text(canvas, translated['subtitle'], store, SUB, 57, 35,
                                                   role='subtitle', max_lines=2)
                need(heading['optical_edge'] == caption['optical_edge'] == logo['optical_edge'] ==
                     (1224 if rtl else 96), 'Marketing text/native logo must share the correct optical rail')
                phone = image_srgb(root / relative)
                # The hardware donor is itself the same-language, same-run held
                # swipe source; only native system-cutout pixels are transplanted.
                donor = image_srgb(root / 'screenshots/concept-a-swipe.png')
                phone = base.native_island(phone, donor)
                base.paste_rounded(canvas, phone, PHONE, 94, shadow=True, border=8)
                detail_specs = b['image3']['native_details'] if position == 3 and b['image3'] else slot.get('details', [])
                details = [append_detail(canvas, root, d) for d in detail_specs]
                if position == 3 and item['language'] == 'en':
                    # Retain the accepted English native composition exactly;
                    # regional marketing copy remains the immutable locale bundle.
                    accepted = ENGLISH3
                    need(sha(accepted) == '1d4ae5bf368d8126d951ec5bcf69bf24a037e5ece024443ca2b4a6666ac14144',
                         'Approved English r5 image 3 changed')
                    retained = image_srgb(accepted)
                    canvas.paste(retained.crop((0, 700, 1320, 2868)), (0, 700))
                filename = slot['file']
                need(filename == translated['file'] and filename.startswith(f'{position:02}-') and
                     not FORBIDDEN.search(' '.join(lines) + ' ' + translated['subtitle']),
                     'Wrong slot filename/order or forbidden copy')
                target = folder / filename
                if position == 3 and store in ('en-US', 'en-GB', 'en-CA'):
                    need(lines == slot['headline_lines'] and translated['subtitle'] == slot['subtitle'],
                         'Exact English r5 reuse cannot discard a regional copy difference')
                    shutil.copyfile(ENGLISH3, target)
                else:
                    canvas.save(target, format='PNG', optimize=True, icc_profile=SRGB_ICC)
                with Image.open(target) as actual:
                    actual.load()
                    need(actual.format == 'PNG' and actual.size == SIZE and actual.mode == 'RGB' and
                         actual.info.get('icc_profile') == SRGB_ICC,
                         'Final PNG must be 1320x2868 RGB with explicit sRGB ICC')
                rendered.append({'file': filename, 'sha256': sha(target),
                                 'source': relative, 'source_sha256': b['native_inputs'][relative]['sha256'],
                                 'phone_box': list(PHONE), 'phone_corner_radius': 94,
                                 'system_cutout_source': 'screenshots/concept-a-swipe.png',
                                 'native_details': details, 'wordmark': logo,
                                 'image3_variant': three_b.variant(item['language']) if position == 3 else None,
                                 'retained_english_native_region': [0, 700, 1320, 2868] if position == 3 and item['language'] == 'en' else None,
                                 'retained_english_evidence': checked_json(ENGLISH3_BINDING) if position == 3 and item['language'] == 'en' else None,
                                 'headline': heading, 'subtitle': caption})
            previews = []
            for name, rows, width in (('00-overview.jpg', rendered, 185),
                                      ('00-search-preview.jpg', rendered[:3], 115)):
                make_strip(folder, [row['file'] for row in rows], width).save(
                    folder / name, quality=93, subsampling=0, progressive=False)
                previews.append({'file': name, 'sha256': sha(folder / name), 'tile_width': width,
                                 'files': [row['file'] for row in rows]})
            face_paths = {str(Path(face['path']).resolve()) for row in rendered
                          for role in ('headline', 'subtitle') for face in row[role]['faces']}
            fonts = [{'path': path, 'sha256': sha(Path(path))} for path in sorted(face_paths)]
            receipt = {'schema': 1, 'status': 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN',
                       'technical_rendering': 'PASS; ten full-resolution PNGs and two previews generated',
                       'store_locale': store, 'ui_language': item['language'], 'rtl': rtl,
                       'canvas': list(SIZE), 'phone_box': list(PHONE), 'phone_corner_radius': 94,
                       'text_rails': {'ltr': 96, 'rtl': 1224, 'head': list(HEAD), 'subtitle': list(SUB)},
                       'native_capture_store_locale': b['pins']['representative'],
                       'capture': b['pins'], 'provenance_sha256': b['provenance_sha256'],
                       'store_alias_sha256': b['alias_sha256'],
                       'native_inputs': {**b['native_inputs'], b['wordmark']['file']: b['wordmark']},
                       'image3_variant': three_b.variant(item['language']),
                       'image3_proof': b['image3'], 'review_bindings': b['review_bindings'],
                       'english3_binding_sha256': sha(ENGLISH3_BINDING) if item['language'] == 'en' else None,
                       'master_sha256': sha(MASTER), 'copy_bundle_sha256': sha(BUNDLE),
                       'font_manifest_sha256': sha(FONT_MANIFEST), 'font_files': fonts,
                       'renderer_sha256': sha(Path(__file__)), 'text_helper_sha256': sha(Path(hb.__file__)),
                       'english_geometry_helper_sha256': sha(Path(base.__file__)),
                       'srgb_icc_sha256': hashlib.sha256(SRGB_ICC).hexdigest(),
                       'outputs': rendered, 'previews': previews,
                       'source_visual_qa': 'NOT RUN', 'native_dialog_language_visual': 'NOT RUN',
                       'final_visual_qa': 'NOT RUN', 'search_scale_visual_qa': 'NOT RUN',
                       'owner_approval': 'NOT RUN', 'store_upload': 'NOT RUN'}
            (folder / 'preview-manifest.json').write_text(json.dumps(receipt, indent=2,
                ensure_ascii=False, sort_keys=True) + '\n', encoding='utf-8')
            result.append({'store_locale': store, 'ui_language': item['language'],
                           'preview_manifest_sha256': sha(folder / 'preview-manifest.json'),
                           'native_provenance_sha256': b['provenance_sha256'],
                           'alias_sha256': b['alias_sha256']})
        # Bind source/code/copy again after the long pass; a mid-render edit must
        # not produce a mixed-generation package.
        need(sha(BUNDLE) == json.loads((stage / stores[0] / 'preview-manifest.json').read_text(encoding='utf-8'))['copy_bundle_sha256'] and
             sha(MASTER) == json.loads((stage / stores[0] / 'preview-manifest.json').read_text(encoding='utf-8'))['master_sha256'],
             'Copy or design changed during render')
        for b in bindings:
            root = b['root']
            receipt = checked_json(stage / b['store_locale'] / 'preview-manifest.json')
            need(sha(root / 'capture_provenance.json') == b['provenance_sha256'] and
                 sha(root / f"store-locale-provenance/{b['store_locale']}.json") == b['alias_sha256'] and
                 all(sha(root / relative) == row['sha256'] for relative, row in b['native_inputs'].items()) and
                 sha(root / 'branding/native-wordmark.png') == b['wordmark']['sha256'] and
                 sha(Path(__file__)) == receipt['renderer_sha256'] and
                 sha(Path(hb.__file__)) == receipt['text_helper_sha256'] and
                 sha(Path(base.__file__)) == receipt['english_geometry_helper_sha256'] and
                 sha(FONT_MANIFEST) == receipt['font_manifest_sha256'] and
                 all(sha(Path(font['path'])) == font['sha256'] for font in receipt['font_files']),
                 'A native source, alias, renderer or font changed during render')
        contact = contact_sheet(stage, stores)
        index = {'schema': 1, 'status': 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN',
                 'store_locale_count': len(stores), 'ui_language_count': len({b['pins']['language'] for b in bindings}),
                 'slot_count': 10 * len(stores), 'full_50_locale_set': len(stores) == 50,
                 'locales': result, 'contact_sheet': contact,
                 'master_sha256': sha(MASTER), 'copy_bundle_sha256': sha(BUNDLE),
                 'source_visual_qa': 'NOT RUN', 'final_visual_qa': 'NOT RUN',
                 'owner_approval': 'NOT RUN', 'store_upload': 'NOT RUN'}
        (stage / 'preview-index.json').write_text(json.dumps(index, indent=2, ensure_ascii=False,
                                           sort_keys=True) + '\n', encoding='utf-8')
        need(not output.exists(), 'Output appeared while rendering; refusing overwrite')
        os.replace(stage, output)
        return index
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def parse_selection(raw: str) -> list[str]:
    if raw == 'all':
        plan = locale_map.plan('all')
        return [store for shard in plan['include'] for capture in shard['captures']
                for store in capture['store_locales']]
    stores = raw.split(',')
    need(bool(stores) and len(set(stores)) == len(stores) and
         all(s in locale_map.LOCALES for s in stores), 'Use all or distinct canonical comma-separated Store locales')
    return stores


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--locales', default='all', help='all (50) or exact Store locale codes, comma-separated')
    args = parser.parse_args()
    stores = parse_selection(args.locales)
    result = render(args.source_root, args.output, stores)
    print('LOCALIZED_PREVIEW_RENDER_PASS', result['store_locale_count'], 'Store locales,',
          result['ui_language_count'], 'UI languages,', result['slot_count'],
          'RGB/sRGB PNG slots; technical render only, visual review NOT RUN')


if __name__ == '__main__':
    main()
