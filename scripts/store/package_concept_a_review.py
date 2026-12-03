#!/usr/bin/env python
"""Package only hash-reviewed English Store images for the H2 visual checkpoint."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

README = """GaleriQ — Concept A · en-US r5 information pack

Ten iPhone Store creatives (1320 × 2868 pixels, PNG/RGB/sRGB), in display order.
00-search-preview.jpg shows the first three at small App Store tile size.
00-overview.jpg shows the complete sequence.

The owner's three final r5 conditions have been checked: no repeated video row on
image 2; identical 96-pixel text rails; 35-pixel larger logo/headline gap.
This English master is supplied for information while localization proceeds.
No screenshots have yet been uploaded to App Store Connect.
App UI and enlarged details use real simulator pixels; the wordmark is native.
"""


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def package(output: Path,target: Path) -> list[str]:
    technical=json.loads((output/'qa-technical.json').read_text(encoding='utf-8'))
    visual=json.loads((output/'visual-review.json').read_text(encoding='utf-8'))
    assert technical['status']=='TECHNICAL_PASS_VISUAL_AND_H2_PENDING' and technical['count']==10
    assert visual['status']=='PASS_FOR_H2_VISUAL_REVIEW_ONLY'
    images=technical['files']
    assert len(images)==10 and visual['reviewed_file_hashes']=={row['file']:row['sha256'] for row in images}
    assert visual['search_preview_sha256']==sha((output/'00-search-preview.jpg').read_bytes())
    assert visual['overview_sha256']==sha((output/'00-overview.jpg').read_bytes())
    entries={'README.txt':README.encode('utf-8')}
    for row in images:
        path=output/row['file']
        data=path.read_bytes()
        assert sha(data)==row['sha256'],row['file']
        entries['en-US/'+row['file']]=data
    for name in ('00-search-preview.jpg','00-overview.jpg'):
        entries[name]=(output/name).read_bytes()
    assert len(entries)==13
    assert not target.exists(),'Never overwrite an earlier H2 delivery'
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for name,data in entries.items():
            z.writestr(name,data)
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        assert set(z.namelist())==set(entries)
        for name,data in entries.items():
            assert z.read(name)==data,name
    return list(entries)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--target',type=Path,required=True)
    args=p.parse_args()
    rows=package(args.output,args.target)
    print('H2_REVIEW_ARCHIVE_PASS',len(rows),'FILES','TEN_RGB_PNGS','TWO_PREVIEWS')
