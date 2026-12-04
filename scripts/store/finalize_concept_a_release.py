#!/usr/bin/env python
"""Offline finalization of 500 real Store PNGs after independent native audit and visual review.

No Apple connection. Never generates or approves a visual review: a reviewer must
supply a per-file, hash-bound PASS document based on the actual final pixels.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import stage_concept_a_release as staged

REVIEW = staged.REPORT.with_name('RELEASE_1_0_2_VISUAL_REVIEW.json')
NATIVE = staged.REPORT.with_name('RELEASE_1_0_2_NATIVE_AUDIT.json')
MARKER = ('LOCALIZED_TECHNICAL_PASS 50 Store locales, 45 UI languages, '
          '500 PNG native-pixel/ICC/hash-bound checks; VISUAL_NOT_RUN')
SHA = re.compile(r'[0-9a-f]{64}\Z')


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError(message)


def load(path: Path) -> dict:
    value = json.loads(path.read_text(encoding='utf-8'))
    require(type(value) is dict, 'JSON object required: ' + str(path))
    return value


def verify_staged(base: dict) -> None:
    require(staged.TARGET.is_dir(), 'No staged real screenshots')
    actual = {p.name for p in staged.TARGET.iterdir() if p.is_dir()}
    require(actual == {row['locale'] for row in base['locales']}, 'Release locale set changed')
    for row in base['locales']:
        folder = staged.TARGET / row['locale']
        require({p.name for p in folder.iterdir()} == {f['file'] for f in row['files']},
                'Release screenshot order/set changed: ' + row['locale'])
        for file in row['files']:
            path = folder / file['file']
            require(not path.is_symlink() and staged.digest(path) == file['sha256'],
                    'Staged PNG differs from independently indexed render: ' + row['locale'] + '/' + file['file'])
    require(staged.CONTACT.is_file() and staged.digest(staged.CONTACT) == base['contact_sheet_sha256'],
            'Staged contact sheet changed')


def verify_visual(review: dict, base: dict) -> None:
    require(review.get('schema') == 1 and review.get('status') == 'PASS' and
            review.get('source_index_sha256') == base['source_index_sha256'] and
            review.get('contact_sheet_sha256') == base['contact_sheet_sha256'] and
            review.get('method') == 'actual final pixels reviewed full-size and search-size' and
            type(review.get('locales')) is list and len(review['locales']) == 50,
            'Visual review missing exact source/contact binding or actual-review method')
    for approved, source in zip(review['locales'], base['locales']):
        require(type(approved) is dict and approved.get('locale') == source['locale'] and
                approved.get('status') == 'PASS' and type(approved.get('files')) is list and
                len(approved['files']) == 10,
                'Unreviewed/reordered visual locale: ' + source['locale'])
        for decision, original in zip(approved['files'], source['files']):
            require(type(decision) is dict and decision.get('file') == original['file'] and
                    decision.get('sha256') == original['sha256'] and
                    all(decision.get(k) == 'PASS' for k in
                        ('status', 'full_size', 'search_size', 'native_ui_language',
                         'not_clipped', 'policy_copy', 'rtl_if_applicable')),
                    'Missing full-size/search/native-UI visual PASS: ' +
                    source['locale'] + '/' + original['file'])


def run_native_auditor(source: Path, native_root: Path, concept: Path, python: Path,
                       index_hash: str) -> dict:
    script = concept / 'scripts/store/audit_concept_a_localized_1320.py'
    require(script.is_file() and native_root.is_dir() and source.is_dir(),
            'Independent auditor/native source/renderer output missing')
    script_hash = staged.digest(script)
    clean = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--',
                            'scripts/store/audit_concept_a_localized_1320.py'], cwd=concept,
                           check=False)
    require(clean.returncode == 0, 'Independent auditor must be committed and unchanged')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=concept,
                                     text=True).strip()
    require(bool(re.fullmatch('[0-9a-f]{40}', commit)), 'Auditor commit not pinned')
    result = subprocess.run([str(python), str(script), '--source-root', str(native_root),
                             '--output', str(source)], cwd=concept, capture_output=True,
                            text=True, timeout=3600, check=False)
    require(result.returncode == 0 and result.stdout.strip() == MARKER,
            'Independent native-pixel auditor failed or did not verify 50×10 (exit ' +
            str(result.returncode) + '; last error: ' + result.stderr[-450:] + ')')
    require(staged.digest(script) == script_hash and
            staged.digest(source / 'preview-index.json') == index_hash and
            subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=concept,
                                    text=True).strip() == commit,
            'Auditor code, commit or renderer index changed during audit')
    return {'schema': 1, 'status': 'PASS', 'auditor_commit': commit,
            'auditor_sha256': script_hash, 'source_index_sha256': index_hash,
            'store_locale_count': 50, 'ui_language_count': 45, 'png_count': 500,
            'auditor_result': MARKER, 'visual_qa': 'NOT RUN', 'apple': 'NOT RUN'}


def finalize(source: Path, native_root: Path, concept: Path, python: Path,
             visual_path: Path) -> dict:
    base = staged.inventory(source)
    require(staged.REPORT.is_file(), 'Unmodified staging receipt required')
    receipt_hash = staged.digest(staged.REPORT)
    require(load(staged.REPORT) == base,
            'Unmodified staging receipt required; no preapproved or stale report')
    require(not REVIEW.exists() and not NATIVE.exists() and visual_path.resolve() != REVIEW.resolve(),
            'Existing approval evidence would be overwritten')
    review_hash = staged.digest(visual_path)
    review = load(visual_path)
    verify_visual(review, base)
    verify_staged(base)
    auditor = run_native_auditor(source, native_root, concept, python,
                                 base['source_index_sha256'])
    require(staged.inventory(source) == base and staged.digest(visual_path) == review_hash,
            'Renderer or visual review changed during independent audit')
    verify_staged(base)
    final = copy.deepcopy(base)
    final['status'] = 'PASS'
    final['independent_native_pixel_audit'] = 'PASS'
    final['final_visual_qa'] = 'PASS'
    final['native_audit_evidence_sha256'] = None  # filled from prepared output
    final['visual_review_evidence_sha256'] = review_hash
    for row in final['locales']:
        row['status'] = 'PASS'
        for file in row['files']:
            file['independent_audit'] = 'PASS'
            file['visual'] = 'PASS'
    temporary = []
    created = []
    try:
        for content in ((json.dumps(auditor, ensure_ascii=False, indent=2) + '\n').encode('utf-8'),
                        visual_path.read_bytes()):
            descriptor, name = tempfile.mkstemp(prefix='.galeriq-final-', dir=staged.REPORT.parent)
            os.close(descriptor)
            temp = Path(name)
            temp.write_bytes(content)
            temporary.append(temp)
        final['native_audit_evidence_sha256'] = staged.digest(temporary[0])
        require(staged.digest(temporary[1]) == review_hash, 'Visual review bytes changed while copying')
        descriptor, name = tempfile.mkstemp(prefix='.galeriq-final-', dir=staged.REPORT.parent)
        os.close(descriptor)
        report_temp = Path(name)
        report_temp.write_text(json.dumps(final, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        temporary.append(report_temp)
        require(staged.inventory(source) == base and staged.digest(staged.REPORT) == receipt_hash,
                'Staging receipt/renderer changed before promotion')
        verify_staged(base)
        for origin, target in ((temporary[0], NATIVE), (temporary[1], REVIEW)):
            require(not target.exists(), 'Approval evidence appeared during promotion')
            os.replace(origin, target)
            created.append(target)
        # Last rename upgrades the receipt only after both evidence files exist.
        os.replace(temporary[2], staged.REPORT)
        return final
    except Exception:
        for path in created:
            if path.exists():
                path.unlink()
        raise
    finally:
        for temp in temporary:
            if temp.exists():
                temp.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--native-root', type=Path, required=True)
    parser.add_argument('--concept-repo', type=Path, required=True)
    parser.add_argument('--auditor-python', type=Path, default=Path(sys.executable))
    parser.add_argument('--visual-review', type=Path, required=True)
    a = parser.parse_args()
    result = finalize(a.source.resolve(), a.native_root.resolve(), a.concept_repo.resolve(),
                      a.auditor_python.resolve(), a.visual_review.resolve())
    print('RELEASE_OFFLINE_AUDIT_VISUAL_PASS', result['locale_count'], 'locales,',
          result['file_count'], 'real PNGs; Deliver classification and Apple NOT RUN')


if __name__ == '__main__':
    main()
