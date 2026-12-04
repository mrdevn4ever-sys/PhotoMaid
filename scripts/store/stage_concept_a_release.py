#!/usr/bin/env python3
"""Stage hash-bound Concept A previews as 01..10 without claiming visual approval.

Run the independent native-source and full-output auditor, then review actual
pixels/AX before using this tool. This tool checks only bytes, order, geometry,
color and renderer receipt bindings; it never talks to Apple or generates UI.

    python scripts/store/stage_concept_a_release.py --source F:/.../rendered-50

Target must not already exist. Output: app-store/screenshots/<locale>/01.png..
10.png, a 50-locale contact sheet, and a per-file offline receipt under docs/review.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile
import zlib

from PIL import Image
from metadata_texts import APPLE_LOCALES, ROOT

TARGET = ROOT / 'app-store' / 'screenshots'
REPORT = ROOT / 'docs' / 'review' / 'RELEASE_1_0_2_FILE_AUDIT.json'
CONTACT = ROOT / 'docs' / 'review' / 'RELEASE_1_0_2_CONTACT_SHEET.jpg'
SIZE = (1320, 2868)
CONTACT_SIZE = (2100, 2800)
# Frozen, already approved Concept A r5 master and its 50-locale copy. The
# release branch deliberately does not carry the concept branch's source JSON.
MASTER_SHA256 = 'ab8f9d85dadfeeabd1a301f1c67aed5355644a86592eb94177911c96652a3ecf'
COPY_SHA256 = '9b7e42d973d9101413ae2e6765622e139a4142a517e0d23d9d60ce5a8aaa3a44'
ICC_SHA256 = '06aea71df99a5edfd2e6c6b7997569f3e9a37a78516df9d617dcb72c6bf598c6'
SLOTS = (
    ('01-swipe.png', 'concept-a-swipe.png'),
    ('02-duplicates-large-files.png', 'concept-a-large-files.png'),
    ('03-confirm-delete.png', 'concept-a-trash.png'),
    ('04-vault.png', 'concept-a-vault.png'),
    ('05-later.png', 'concept-a-later.png'),
    ('06-months.png', 'concept-a-v4-months.png'),
    ('07-analysis.png', 'concept-a-v4-smart-review.png'),
    ('08-collage.png', 'concept-a-collage.png'),
    ('09-editor.png', 'concept-a-editor.png'),
    ('10-games.png', 'concept-a-games.png'),
)
ENGLISH_STORES = frozenset(('en-US', 'en-GB', 'en-AU', 'en-CA'))
SHA256 = re.compile(r'[0-9a-f]{64}\Z')
POSITIVE = re.compile(r'[1-9][0-9]*\Z')
COMMIT = re.compile(r'[0-9a-f]{40}\Z')


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding='utf-8'))
    require(type(data) is dict, f'Expected JSON object: {path}')
    return data


def safe_member(name: str) -> bool:
    return type(name) is str and Path(name).name == name and name not in ('.', '..')


def inventory(source: Path) -> dict:
    """Read and verify all renderer receipts before touching the release tree."""
    require(len(APPLE_LOCALES) == len(set(APPLE_LOCALES)) == 50,
            'Metadata must declare exactly 50 distinct Store locales')
    source = source.resolve(strict=True)
    require(source.is_dir() and not source.is_relative_to(ROOT),
            'Renderer output must be outside the release repository')
    index_path = source / 'preview-index.json'
    index = load(index_path)
    require(index.get('schema') == 1 and
            index.get('status') == 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN' and
            index.get('master_sha256') == MASTER_SHA256 and
            index.get('copy_bundle_sha256') == COPY_SHA256 and
            index.get('ui_language_count') == 45,
            'Renderer index schema/status/master/copy/UI-language binding differs')
    rows = index.get('locales')
    require(type(rows) is list and len(rows) == 50 and
            index.get('store_locale_count') == 50 and
            index.get('slot_count') == 500 and
            index.get('full_50_locale_set') is True,
            'Renderer index must declare exactly 50 locales and 500 outputs')
    locales = [row.get('store_locale') for row in rows if type(row) is dict]
    require(len(locales) == 50 and len(set(locales)) == 50 and
            set(locales) == set(APPLE_LOCALES), 'Renderer locales differ from release metadata')
    require({p.name for p in source.iterdir()} == set(locales) |
            {'preview-index.json', '00-locale-contact-sheet.jpg'},
            'Unexpected or missing source members')
    contact = index.get('contact_sheet')
    contact_path = source / '00-locale-contact-sheet.jpg'
    require(type(contact) is dict and contact.get('file') == contact_path.name and
            contact.get('store_locale_count') == 50 and contact.get('columns') == 5 and
            contact.get('rows') == 10 and contact.get('cell') == [420, 280] and
            contact.get('sha256') == digest(contact_path),
            'Contact sheet does not match 50-locale renderer receipt')
    with Image.open(contact_path) as sheet:
        sheet.load()
        require(sheet.format == 'JPEG' and sheet.mode == 'RGB' and sheet.size == CONTACT_SIZE,
                'Contact sheet is not the full 50-locale RGB JPEG')
    checked = []
    for index_row in rows:
        loc = index_row['store_locale']
        folder = source / loc
        require(folder.is_dir(), f'Missing source locale {loc}')
        manifest_path = folder / 'preview-manifest.json'
        manifest = load(manifest_path)
        require(type(index_row) is dict and
                digest(manifest_path) == index_row.get('preview_manifest_sha256') and
                manifest.get('schema') == 1 and manifest.get('store_locale') == loc and
                manifest.get('ui_language') == index_row.get('ui_language') and
                (loc in ENGLISH_STORES) == (manifest.get('ui_language') == 'en') and
                manifest.get('canvas') == list(SIZE) and
                manifest.get('status') == 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN' and
                manifest.get('master_sha256') == index.get('master_sha256') and
                manifest.get('copy_bundle_sha256') == index.get('copy_bundle_sha256') and
                manifest.get('srgb_icc_sha256') == ICC_SHA256 and
                manifest.get('provenance_sha256') == index_row.get('native_provenance_sha256') and
                manifest.get('store_alias_sha256') == index_row.get('alias_sha256') and
                type(manifest.get('review_bindings')) is dict and bool(manifest['review_bindings']),
                f'Unbound renderer manifest, provenance, copy or profile: {loc}')
        variant = ('r5-english-ios-dialog' if loc in ENGLISH_STORES
                   else '3b-native-app-trash-no-dialog')
        require(manifest.get('image3_variant') == variant,
                f'Wrong native image-3 variant: {loc}')
        capture = manifest.get('capture')
        require(type(capture) is dict and
                capture.get('language') == manifest['ui_language'] and
                capture.get('branch') == 'hermes/store-concept-a-en' and
                type(capture.get('commit')) is str and COMMIT.fullmatch(capture['commit']) and
                all(type(capture.get(k)) is str and POSITIVE.fullmatch(capture[k])
                    for k in ('run_id', 'run_attempt')) and
                type(capture.get('representative')) is str and capture['representative'] in APPLE_LOCALES,
                f'Missing or invalid native capture run/attempt: {loc}')
        native_inputs = manifest.get('native_inputs')
        require(type(native_inputs) is dict and len(native_inputs) >= 12,
                f'Native source hash records missing: {loc}')
        outputs = manifest.get('outputs')
        require(type(outputs) is list and len(outputs) == 10 and
                len({r.get('file') for r in outputs if type(r) is dict}) == 10,
                f'Exactly ten distinct output records required: {loc}')
        require({p.name for p in folder.iterdir()} ==
                {r['file'] for r in outputs} |
                {'preview-manifest.json', '00-overview.jpg', '00-search-preview.jpg'},
                f'Unexpected/missing files in rendered locale: {loc}')
        files = []
        for pos, (row, (name, native_name)) in enumerate(zip(outputs, SLOTS), 1):
            source_name = 'screenshots/' + native_name
            source_record = native_inputs.get(source_name)
            require(safe_member(name) and type(row) is dict and row.get('file') == name and
                    row.get('source') == source_name and row.get('image3_variant') ==
                    (variant if pos == 3 else None) and
                    type(source_record) is dict and
                    type(row.get('source_sha256')) is str and
                    SHA256.fullmatch(row['source_sha256']) and
                    row['source_sha256'] == source_record.get('sha256') and
                    type(row.get('sha256')) is str and SHA256.fullmatch(row['sha256']),
                    f'Wrong master slot, scene or native hash: {loc}/{pos:02}')
            path = folder / name
            require(not path.is_symlink() and digest(path) == row['sha256'],
                    f'Rendered file hash mismatch: {loc}/{name}')
            with path.open('rb') as stream:
                header = stream.read(33)
            require(len(header) == 33 and header[:8] == b'\x89PNG\r\n\x1a\n' and
                    header[12:16] == b'IHDR' and
                    struct.unpack('>IIBB', header[16:26]) == (*SIZE, 8, 2) and
                    zlib.crc32(header[12:29]) == struct.unpack('>I', header[29:33])[0],
                    f'Wrong PNG 8-bit RGB IHDR or CRC: {loc}/{name}')
            with Image.open(path) as image:
                image.load()
                icc = image.info.get('icc_profile')
                require(image.format == 'PNG' and image.size == SIZE and
                        image.mode == 'RGB' and 'transparency' not in image.info and
                        type(icc) is bytes and hashlib.sha256(icc).hexdigest() == ICC_SHA256,
                        f'Wrong PNG dimensions/color/sRGB ICC: {loc}/{name}')
            files.append({'file': f'{pos:02}.png', 'source_file': name,
                          'sha256': row['sha256'], 'size_bytes': path.stat().st_size,
                          'pixels': list(SIZE), 'mode': 'RGB',
                          'render_integrity': 'PASS', 'independent_audit': 'NOT RUN',
                          'visual': 'NOT RUN', 'apple': 'NOT RUN',
                          'native_source': source_name,
                          'native_source_sha256': row['source_sha256']})
        checked.append({'locale': loc, 'ui_language': manifest.get('ui_language'),
                        'rtl': manifest.get('rtl'), 'capture': capture,
                        'renderer_manifest_sha256': index_row['preview_manifest_sha256'],
                        'status': 'RENDER_INTEGRITY_PASS_AUDIT_NOT_RUN', 'files': files})
    return {'schema': 2, 'status': 'RENDER_INTEGRITY_PASS_AUDIT_NOT_RUN',
            'source_index_sha256': digest(index_path), 'contact_sheet_sha256': contact['sha256'],
            'master_sha256': MASTER_SHA256, 'copy_bundle_sha256': COPY_SHA256,
            'locale_count': 50, 'file_count': 500, 'locales': checked,
            'independent_native_pixel_audit': 'NOT RUN', 'final_visual_qa': 'NOT RUN',
            'deliver_device_preflight': 'NOT RUN', 'apple_upload': 'NOT RUN'}


def stage(source: Path) -> dict:
    report = inventory(source)
    require(not TARGET.exists() and not REPORT.exists() and not CONTACT.exists(),
            'Refusing to overwrite existing release screenshots, audit or contact sheet')
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix='.galeriq-screenshots-', dir=TARGET.parent))
    contact_temp = None
    report_temp = None
    promoted = []
    try:
        for row in report['locales']:
            loc = row['locale']
            output = staged / loc
            output.mkdir()
            for file in row['files']:
                shutil.copyfile(source / loc / file['source_file'], output / file['file'])
                require(digest(output / file['file']) == file['sha256'],
                        f'Copy differs from renderer: {loc}/{file["file"]}')
        # Prepare all three outputs before promoting any one of them.
        descriptor, name = tempfile.mkstemp(prefix='.galeriq-contact-', dir=REPORT.parent)
        os.close(descriptor)
        contact_temp = Path(name)
        shutil.copyfile(source / '00-locale-contact-sheet.jpg', contact_temp)
        require(digest(contact_temp) == report['contact_sheet_sha256'], 'Contact sheet copy changed')
        descriptor, name = tempfile.mkstemp(prefix='.galeriq-audit-', dir=REPORT.parent)
        os.close(descriptor)
        report_temp = Path(name)
        report_temp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        # Recheck every original before promotion: an edit during the copy
        # cannot silently mix capture generations in this release package.
        require(inventory(source) == report, 'Renderer inputs changed during transfer')
        for target in (TARGET, CONTACT, REPORT):
            require(not target.exists(), 'Release target appeared during transfer')
        for origin, target in ((staged, TARGET), (contact_temp, CONTACT), (report_temp, REPORT)):
            require(not target.exists(), 'Release target appeared during promotion')
            os.replace(origin, target)
            promoted.append(target)
        return report
    except Exception:
        # No partial release package may survive a failed later rename.
        for path in reversed(promoted):
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()
        raise
    finally:
        if staged.exists():
            shutil.rmtree(staged)
        for path in (contact_temp, report_temp):
            if path is not None and path.exists():
                path.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='complete renderer output outside repo')
    args = parser.parse_args()
    report = stage(args.source.resolve())
    print(f'RELEASE_RENDER_INTEGRITY_PASS {report["locale_count"]} locales, '
          f'{report["file_count"]} bound PNGs; independent audit/visual/deliver NOT RUN')


if __name__ == '__main__':
    main()
