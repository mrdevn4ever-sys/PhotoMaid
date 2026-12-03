#!/usr/bin/env python
"""Independent r5 audit: capture binding, real logo/system chrome, native pixels and exports.

TECHNICAL_PASS is not visual approval, H2 acceptance or App Store authorization.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import re
import struct
from pathlib import Path
from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageOps, ImageStat

SIZE=(1320,2868)
BAD=re.compile(r'free|gratis|kostenlos|\bfrei\b|\blibre\b|\blivre\b|photomaid',re.I)


def sha(p:Path)->str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def source_image(p:Path)->Image.Image:
    im=ImageOps.exif_transpose(Image.open(p))
    icc=im.info.get('icc_profile')
    if icc:
        im=ImageCms.profileToProfile(im,ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                     ImageCms.createProfile('sRGB'),outputMode='RGBA' if 'A' in im.getbands() else 'RGB')
    return im.convert('RGB')


def equal_masked(a:Image.Image,b:Image.Image,mask:Image.Image,what:str)->int:
    assert a.size==b.size==mask.size,what
    n=mask.histogram()[255]
    assert n>25_000,(what,'insufficient protected pixels',n)
    diff=Image.composite(ImageChops.difference(a,b),Image.new('RGB',a.size),mask)
    assert diff.getbbox() is None,(what,'native protected pixels differ',diff.getbbox())
    return n


def logo_check(final:Image.Image,source:Path,edge:int)->None:
    with Image.open(source) as raw:
        native=raw.convert('RGBA')
    box=native.getchannel('A').getbbox()
    assert box and native.size==(1280,512), 'Native ImageRenderer export or alpha missing'
    native=native.crop(box)
    w=500
    h=round(native.height*w/native.width)
    assert w<=native.width and h<=native.height
    native=native.resize((w,h),Image.Resampling.LANCZOS)
    # Reconstruct only the untouched marketing background, never the glyph.
    grad=Image.new('RGB',(w,h))
    for y in range(h):
        full_y=y+56
        t=full_y/(SIZE[1]-1)
        t=t*t*(3-2*t)
        color=tuple(round(a+(b-a)*t) for a,b in zip((224,239,249),(234,244,251)))
        ImageDraw.Draw(grad).line((0,y,w,y),fill=color)
    grad.paste(native,(0,0),native)
    actual=final.crop((edge,56,edge+w,56+h))
    assert ImageChops.difference(grad,actual).getbbox() is None,'Native vault-dial Q was recolored or redrawn'

def text_rail_check(final:Image.Image,edge:int)->dict:
    gray=final.convert('L')
    extents=[]
    for y0,y1 in ((45,210),(245,505),(520,680)):
        ink=gray.crop((0,y0,SIZE[0],y1)).point(lambda value:255 if value<150 else 0)
        region=ink.getbbox()
        assert region,'Missing logo, headline or subtitle ink'
        extents.append((region[0],region[1]+y0,region[2],region[3]+y0))
    assert [r[0] for r in extents]==[edge]*3,'Visible glyphs do not share one left edge'
    gap=extents[1][1]-extents[0][3]
    assert 70<=gap<=100,'Logo-to-headline gap incorrect'
    return {'visible_left_edge':edge,'logo_headline_gap_px':gap}


def check_phone(final:Image.Image,raw:Image.Image,box:list[int],overlays:list[dict],label:str)->int:
    x0,y0,x1,y1=box
    w,h=x1-x0,y1-y0
    assert raw.size==(1206,2622) and (w,h)==(960,2087)
    native=raw.resize((w,h),Image.Resampling.LANCZOS)
    shown=final.crop(box)
    mask=Image.new('L',(w,h),0)
    d=ImageDraw.Draw(mask)
    d.rectangle((40,40,w-41,h-41),fill=255)
    # Only the physical system cutout comes from the same real native simctl shot.
    s=w/1206
    d.rectangle((round(390*s),round(25*s),round(816*s),round(172*s)),fill=0)
    # Callout content and its blurred shadow intentionally occlude the phone.
    for item in overlays:
        a,b,c,e=item['box']
        d.rectangle((max(0,a-x0-100),max(0,b-y0-100),min(w,c-x0+100),min(h,e-y0+100)),fill=0)
    pixels=equal_masked(native,shown,mask,label+': whole native phone')
    cx=x0+round(603*s)
    cy=y0+round(100*s)
    assert max(final.getpixel((cx,cy)))<8,label+': actual system island absent'
    return pixels


def check_detail(final:Image.Image,raw:Image.Image,item:dict,label:str,occluded_below:bool=False)->int:
    crop=item['crop']
    box=item['box']
    x0,y0,x1,y1=box
    l,t,r,b=crop
    assert 0<=l<r<=raw.width and 0<=t<b<=raw.height and 0<=x0<x1<=SIZE[0] and 0<=y0<y1<=SIZE[1]
    w,h=x1-x0,y1-y0
    assert w<=r-l and h<=b-t and abs((r-l)/(b-t)-w/h)<.004,label+': no upscaling/distortion'
    expected=raw.crop(crop).resize((w,h),Image.Resampling.LANCZOS)
    shown=final.crop(box)
    mask=Image.new('L',(w,h),0)
    inset=145 if item.get('system_dialog') else 40
    ImageDraw.Draw(mask).rectangle((inset,inset,w-inset-1,h-(125 if occluded_below else inset)-1),fill=255)
    return equal_masked(expected,shown,mask,label+': native detail')


def audit(source:Path,output:Path,copy_path:Path)->dict:
    design=json.loads(copy_path.read_text(encoding='utf-8'))
    slots=design['slots']
    manifest=json.loads((output/'preview-manifest.json').read_text(encoding='utf-8'))
    p=json.loads((source/'capture_provenance.json').read_text(encoding='utf-8'))
    attempt_path=output/'attempt-api-readback.json'
    attempt=json.loads(attempt_path.read_text(encoding='utf-8'))
    assert attempt['status']=='PASS' and attempt['event']=='workflow_dispatch'
    assert attempt['run_id']==str(p['workflow_run']) and str(attempt['attempt'])==str(p['run_attempt'])
    assert attempt['head_sha']==p['commit'] and attempt['head_branch']==p['branch']
    assert attempt['source_provenance_sha256']==sha(source/'capture_provenance.json')
    assert attempt['conclusion']=='success' and attempt['job_conclusion']=='success'
    assert attempt['job_steps'] and all(s['conclusion']=='success' for s in attempt['job_steps'])
    fixture_path=source/'fixture-manifest.json'
    fixture=json.loads(fixture_path.read_text(encoding='utf-8'))
    assert sha(fixture_path)==p['fixture_manifest_sha256'],'Video evidence is not bound to this capture'
    assert design['locale']=='en-US' and tuple(design['canvas'])==SIZE and len(slots)==10
    assert design['phone_box']==[180,700,1140,2787] and design['phone_corner_radius']==94
    assert design['text_edge']==96 and design['headline_top']==255 and design['subtitle_top']==528
    assert slots[1]['headline_lines']==['Spot large files.','Find duplicates.']
    assert slots[8]['headline_lines']==['Edit a look.','Keep the original.']
    assert slots[4]['source']=='concept-a-later.png'
    assert len(slots[1]['details'])==len(slots[2]['details'])==2
    assert slots[1]['details'][0]['box'][3]>=slots[1]['details'][1]['box'][1], 'Repeated native row exposed between callouts'
    assert slots[2]['details'][1]['system_dialog'] is True
    assert p['status']=='PASS' and p['fresh_capture'] is True and p['branch']=='hermes/store-concept-a-en'
    assert p['app_language']=='en' and p['sample_media_audit']['status']=='PASS'
    assert all(p['v4_audits'][key]['status']=='PASS' for key in ('capture_test','native_screens','sample_media'))
    videos=[r for r in fixture['records'] if r['file'].endswith('.mp4')]
    assert len(videos)==2 and all(r['video']['duration']>=60 and r['video']['full_decode']=='PASS' and r['bytes']>110_000_000 for r in videos),'Real measured long videos required'
    assert manifest['status']=='VISUAL_PREVIEW_NOT_STORE_READY' and manifest['locale']=='en-US'
    assert manifest['provenance_sha256']==sha(source/'capture_provenance.json')
    assert manifest['capture_commit']==p['commit'] and str(manifest['workflow_run'])==str(p['workflow_run']) and str(manifest['run_attempt'])==str(p['run_attempt'])
    assert len(manifest['outputs'])==10 and [r['file'] for r in manifest['outputs']]==[r['file'] for r in slots]
    assert sorted(x.name for x in output.glob('??-*.png'))==sorted(s['file'] for s in slots)
    pfiles={r['file']:r for r in p['outputs']}
    needed={'screenshots/concept-a-swipe.png','branding/native-wordmark.png'}
    for slot in slots:
        needed.add('screenshots/'+slot['source'])
        needed.update('screenshots/'+d['source'] for d in slot.get('details',[]))
    assert set(manifest['native_inputs'])==needed
    for name in needed:
        bound=p['branding'] if name.startswith('branding/') else pfiles[name]
        assert sha(source/name)==bound['sha256']==manifest['native_inputs'][name]['sha256'],name
    results=[]
    for i,(slot,row) in enumerate(zip(slots,manifest['outputs']),1):
        name=slot['file']
        assert name.startswith(f'{i:02}-') and row['file']==name and row['source']==slot['source']
        assert not BAD.search(slot['headline']+' '+slot['subtitle']),name+': forbidden copy'
        assert ' '.join(slot['headline_lines'])==slot['headline'] and row['headline']['lines']==slot['headline_lines']
        assert row['headline']['box']==[96,255,1254,495]
        assert row['subtitle']['font_size']>=42 and row['subtitle']['box']==[96,528,1254,655]
        assert row['phone_box']==design['phone_box'] and row['phone_corner_radius']==94
        assert row['system_cutout_source']=='concept-a-swipe.png'
        assert row['native_details']==[{'source':d['source'],'native_crop':d['crop'],'target_box':d['box'],
                                        'native_dialog_cutout':bool(d.get('system_dialog'))} for d in slot.get('details',[])]
        target=output/name
        data=target.read_bytes()
        assert data[:8]==b'\x89PNG\r\n\x1a\n' and data[12:16]==b'IHDR'
        assert struct.unpack('>IIBB',data[16:26])==(*SIZE,8,2),name+': 8-bit RGB PNG required'
        assert sha(target)==row['sha256']
        with Image.open(target) as im:
            im.load()
            assert im.size==SIZE and im.mode=='RGB' and 'A' not in im.getbands()
            icc=im.info.get('icc_profile')
            assert icc and 'sRGB' in ImageCms.getProfileName(ImageCms.ImageCmsProfile(io.BytesIO(icc)))
            final=im.copy()
        logo_check(final,source/'branding/native-wordmark.png',design['text_edge'])
        rail=text_rail_check(final,design['text_edge'])
        raw=source_image(source/'screenshots'/slot['source'])
        base_pixels=check_phone(final,raw,design['phone_box'],slot.get('details',[]),name)
        details=[]
        for n,d in enumerate(slot.get('details',[])):
            shot=source_image(source/'screenshots'/d['source'])
            details.append(check_detail(final,shot,d,name,occluded_below=i in (2,3) and n==0))
        results.append({'file':name,'sha256':row['sha256'],'sRGB':True,'native_phone_pixels':base_pixels,
                        'native_detail_pixels':details,'native_wordmark_pixels':True,'native_system_cutout':True,
                        'marketing_text_rail':rail})
    for name,indices,width in [('00-overview.jpg',range(10),185),('00-search-preview.jpg',range(3),115)]:
        thumb=Image.open(output/name).convert('RGB')
        gap=12
        height=round(width*SIZE[1]/SIZE[0])
        assert thumb.size==(gap+(width+gap)*len(indices),height+2*gap)
        for pos,j in enumerate(indices):
            with Image.open(output/results[j]['file']) as raw:
                expected=raw.resize((width,height),Image.Resampling.LANCZOS)
            actual=thumb.crop((gap+pos*(width+gap),gap,gap+pos*(width+gap)+width,gap+height))
            assert max(ImageStat.Stat(ImageChops.difference(expected,actual)).mean)<8,(name,pos)
    report={'status':'TECHNICAL_PASS_VISUAL_AND_H2_PENDING','count':len(results),'canvas':list(SIZE),
            'provenance_sha256':manifest['provenance_sha256'],
            'attempt_api_readback_sha256':sha(attempt_path),'files':results,
            'previews':['00-overview.jpg','00-search-preview.jpg'],
            'measured_videos':[{'sha256':v['sha256'],'bytes':v['bytes'],'seconds':v['video']['duration']} for v in videos]}
    (output/'qa-technical.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--source',required=True,type=Path)
    a.add_argument('--output',required=True,type=Path)
    a.add_argument('--copy',required=True,type=Path)
    opts=a.parse_args()
    r=audit(opts.source,opts.output,opts.copy)
    print('TECHNICAL_PASS',r['count'],'RGB/sRGB','NO_ALPHA','NO_NATIVE_UPSCALE','SOURCE_PIXELS_MATCH','REAL_VIDEOS')
