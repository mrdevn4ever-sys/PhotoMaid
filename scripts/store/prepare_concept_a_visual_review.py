#!/usr/bin/env python
"""Make a 50×10 hash-bound visual-review checklist; never auto-approve pixels.

Usage: python scripts/store/prepare_concept_a_visual_review.py --source <rendered-50> --output <scratch/visual-review.json>
The reviewer must inspect the actual final files, then deliberately change each
individual gate to PASS and record any failures. The finalizer will reject this
untouched template.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile

import finalize_concept_a_release as final
import stage_concept_a_release as staged

GATES = ('status', 'full_size', 'search_size', 'native_ui_language',
         'not_clipped', 'policy_copy', 'rtl_if_applicable')


def prepare(source: Path, output: Path) -> dict:
    base = staged.inventory(source)
    final.require(staged.REPORT.is_file() and final.load(staged.REPORT) == base,
                  'Unchanged 50×10 staging receipt required before visual review')
    final.verify_staged(base)
    final.require(not output.exists() and not output.resolve().is_relative_to(staged.ROOT.resolve()),
                  'Checklist must be NEW and outside the release repository')
    review = {
        'schema': 1,
        'status': 'NOT RUN',
        'source_index_sha256': base['source_index_sha256'],
        'contact_sheet_sha256': base['contact_sheet_sha256'],
        'method': 'NOT RUN',
        'locales': [{
            'locale': row['locale'],
            'ui_language': row['ui_language'],
            'rtl': row['rtl'],
            'capture': row['capture'],
            'status': 'NOT RUN',
            'files': [dict(file=file['file'], sha256=file['sha256'],
                           native_source_sha256=file['native_source_sha256'],
                           **{gate: 'NOT RUN' for gate in GATES}) for file in row['files']]
        } for row in base['locales']]
    }
    final.require(len(review['locales']) == 50 and
                  sum(len(row['files']) for row in review['locales']) == 500 and
                  all(file[gate] == 'NOT RUN' for row in review['locales']
                      for file in row['files'] for gate in GATES),
                  'Review checklist must contain exactly 500 unapproved files')
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix='.galeriq-visual-', dir=output.parent)
    os.close(descriptor)
    temporary = Path(name)
    try:
        temporary.write_text(json.dumps(review, ensure_ascii=False, indent=2) + '\n',
                             encoding='utf-8')
        final.verify_staged(base)
        final.require(not output.exists(), 'Checklist appeared while preparing it')
        os.replace(temporary, output)
    finally:
        if temporary.exists():
            temporary.unlink()
    return review


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    review = prepare(args.source.resolve(), args.output.resolve())
    print('VISUAL_REVIEW_TEMPLATE_NOT_RUN', len(review['locales']), 'locales,',
          sum(len(row['files']) for row in review['locales']), 'unapproved files')


if __name__ == '__main__':
    main()
