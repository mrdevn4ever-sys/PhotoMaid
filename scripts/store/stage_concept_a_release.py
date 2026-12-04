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
import shutil
import tempfile

from PIL import Image
from metadata_texts import APPLE_LOCALES, ROOT

TARGET = ROOT / 'app-store' / 'screenshots'
REPORT = ROOT / 'docs' / 'review' / 'RELEASE_1_0_2_FILE_AUDIT.json'
CONTACT = ROOT / 'docs' / 'review' / 'RELEASE_1_0_2_CONTACT_SHEET.jpg'
SIZE = (1320, 2868)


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
    require(type(contact) is dict and contact.get('file') == '00-locale-contact-sheet.jpg' and
            contact.get('store_locale_count') == 50 and
            digest(source / '00-locale-contact-sheet.jpg') == contact.get('sha256'),
            'Contact sheet does not match 50-locale renderer receipt')
    checked = []
    for index_row in rows:
        loc = index_row['store_locale']
        folder = source / loc
        require(folder.is_dir(), f'Missing source locale {loc}')
        manifest_path = folder / 'preview-manifest.json'
        manifest = load(manifest_path)
        require(digest(manifest_path) == index_row.get('preview_manifest_sha256') and
                manifest.get('store_locale') == loc and manifest.get('canvas') == list(SIZE) and
                manifest.get('status') == 'TECHNICAL_PREVIEW_VISUAL_NOT_RUN',
                f'Unbound renderer manifest: {loc}')
        capture = manifest.get('capture')
        require(type(capture) is dict and all(capture.get(k) for k in
                ('run_id', 'run_attempt', 'commit', 'branch', 'language')),
                f'Missing native capture attempt: {loc}')
        outputs = manifest.get('outputs')
        require(type(outputs) is list and len(outputs) == 10 and
                len({r.get('file') for r in outputs if type(r) is dict}) == 10,
                f'Exactly ten distinct output records required: {loc}')
        require({p.name for p in folder.iterdir()} ==
                {r['file'] for r in outputs} |
                {'preview-manifest.json', '00-overview.jpg', '00-search-preview.jpg'},
                f'Unexpected/missing files in rendered locale: {loc}')
        files = []
        for pos, row in enumerate(outputs, 1):
            name = row['file']
            require(safe_member(name) and name.startswith(f'{pos:02}-') and
                    name.lower().endswith('.png'), f'Wrong position/name: {loc}/{name}')
            path = folder / name
            require(digest(path) == row.get('sha256'), f'Rendered file hash mismatch: {loc}/{name}')
            with Image.open(path) as image:
                image.load()
                require(image.format == 'PNG' and image.size == SIZE and
                        image.mode == 'RGB' and image.info.get('icc_profile'),
                        f'Wrong PNG dimensions/color/ICC: {loc}/{name}')
            files.append({'file': f'{pos:02}.png', 'source_file': name,
                          'sha256': row['sha256'], 'size_bytes': path.stat().st_size,
                          'pixels': list(SIZE), 'mode': 'RGB',
                          'technical': 'PASS', 'visual': 'NOT RUN', 'apple': 'NOT RUN',
                          'native_source_sha256': row.get('source_sha256')})
        checked.append({'locale': loc, 'ui_language': manifest.get('ui_language'),
                        'rtl': manifest.get('rtl'), 'capture': capture,
                        'renderer_manifest_sha256': index_row['preview_manifest_sha256'],
                        'status': 'TECHNICAL_PASS_VISUAL_NOT_RUN', 'files': files})
    return {'schema': 1, 'status': 'TECHNICAL_PASS_VISUAL_NOT_RUN',
            'source_index_sha256': digest(index_path), 'contact_sheet_sha256': contact['sha256'],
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
    try:
        for row in report['locales']:
            loc = row['locale']
            output = staged / loc
            output.mkdir()
            for file in row['files']:
                shutil.copyfile(source / loc / file['source_file'], output / file['file'])
                require(digest(output / file['file']) == file['sha256'],
                        f'Copy differs from renderer: {loc}/{file["file"]}')
        # Recheck every original before promotion: an edit during the copy
        # cannot silently mix capture generations in this release package.
        require(inventory(source) == report, 'Renderer inputs changed during transfer')
        require(not TARGET.exists(), 'Screenshot target appeared during transfer')
        os.replace(staged, TARGET)
        shutil.copyfile(source / '00-locale-contact-sheet.jpg', CONTACT)
        require(digest(CONTACT) == report['contact_sheet_sha256'], 'Contact sheet copy changed')
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        return report
    finally:
        if staged.exists():
            shutil.rmtree(staged)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='complete renderer output outside repo')
    args = parser.parse_args()
    report = stage(args.source.resolve())
    print(f'RELEASE_SCREENSHOTS_TECHNICAL_PASS {report["locale_count"]} locales, '
          f'{report["file_count"]} bound PNGs; independent audit/visual/deliver NOT RUN')


if __name__ == '__main__':
    main()
