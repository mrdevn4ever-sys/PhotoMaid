#!/usr/bin/env python
"""Render 1320x2868 Concept A previews from hash-bound native simulator PNGs.

No app UI is redrawn: every phone and detail crop is a genuine screenshot.
The output is a visual preview until independent visual/locale/review gates pass.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re

from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[2]
COPY = ROOT / "app-store/concepts/A/r5-copy-en.json"
SIZE = (1320, 2868)
INK = (28, 25, 22)
FONT_HEAD = ROOT / "PhotoMaid/Resources/Fonts/PMDisplay-Bold.ttf"
FONT_TEXT = ROOT / "PhotoMaid/Resources/Fonts/PMText-Medium.ttf"
FONT_BOLD = ROOT / "PhotoMaid/Resources/Fonts/PMText-Bold.ttf"
FORBIDDEN = re.compile(r"free|gratis|kostenlos|\bfrei\b|\blibre\b|\blivre\b|photomaid", re.I)
SRGB_ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def native_sources(root: Path, copy: dict) -> tuple[dict, dict]:
    provenance_path = root / "capture_provenance.json"
    p = json.loads(provenance_path.read_text(encoding="utf-8"))
    assert p.get("status") == "PASS" and p.get("fresh_capture") is True
    assert p.get("app_language") == copy["language"] and p.get("branch") == "hermes/store-concept-a-en"
    assert p.get("sample_media_audit", {}).get("status") == "PASS"
    for key in ("capture_test", "native_screens", "sample_media"):
        assert p["v4_audits"][key]["status"] == "PASS", key
    expected = {row["file"]: row for row in p["outputs"]}
    requested = {"screenshots/" + slot["source"] for slot in copy["slots"]}
    for slot in copy["slots"]:
        for d in slot.get("details", []) + ([slot["detail"]] if "detail" in slot else []):
            requested.add("screenshots/" + d["source"])
    requested.add("branding/native-wordmark.png")
    required = {}
    for relative in requested:
        path = root / relative
        data = path.read_bytes()
        row = p["branding"] if relative.startswith("branding/") else expected[relative]
        assert row["sha256"] == digest(data), relative + ": source does not match capture provenance"
        with Image.open(io.BytesIO(data)) as im:
            assert im.format == "PNG" and im.size == (row["width"], row["height"]), relative
            if relative.startswith("screenshots/"):
                assert im.size == (1206, 2622), relative
        required[relative] = {"sha256": digest(data), "bytes": len(data)}
    return p, required


def photo(path: Path) -> Image.Image:
    im = ImageOps.exif_transpose(Image.open(path))
    icc = im.info.get("icc_profile")
    if icc:
        im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                       ImageCms.createProfile("sRGB"), outputMode="RGBA" if "A" in im.getbands() else "RGB")
    return im.convert("RGB")


def gradient() -> Image.Image:
    top, bottom = (224, 239, 249), (234, 244, 251)
    pixels = []
    for y in range(SIZE[1]):
        t = y / (SIZE[1] - 1)
        t = t * t * (3 - 2 * t)
        pixels.append(tuple(round(a + (b-a)*t) for a,b in zip(top,bottom)))
    column = Image.new("RGB", (1, SIZE[1]))
    column.putdata(pixels)
    return column.resize(SIZE)


def fit(text: str, face: Path, box: tuple[int,int,int,int], preferred: int, minimum: int,
        max_lines: int = 2, forced_lines: list[str] | None = None) -> tuple[ImageFont.FreeTypeFont, list[str], list[int]]:
    assert not FORBIDDEN.search(text), "Forbidden text in marketing copy"
    x0,y0,x1,y1 = box
    words = text.split()
    if forced_lines is not None:
        assert 0 < len(forced_lines) <= max_lines and ' '.join(forced_lines) == text
        variants = [forced_lines]
    else:
        variants = [[text]] if max_lines == 1 else [[text]] + [[" ".join(words[:i])," ".join(words[i:])] for i in range(1,len(words))]
    for size in range(preferred, minimum-1, -1):
        font = ImageFont.truetype(str(face),size)
        rows = []
        for lines in variants:
            if not all(lines):
                continue
            bounds = [font.getbbox(s) for s in lines]
            widths = [b[2]-b[0] for b in bounds]
            ascent, descent = font.getmetrics()
            step = ascent + descent + 7
            height = (len(lines)-1)*step + max(b[3]-b[1] for b in bounds)
            if max(widths) <= x1-x0 and height <= y1-y0:
                penalty = abs(widths[0] - widths[-1]) + (0 if len(lines)==2 else 800)
                if lines[0].endswith("."):
                    penalty -= 70
                rows.append((penalty, lines, step))
        if rows:
            _,lines,step = min(rows,key=lambda row:row[0])
            return font,lines,[y0+i*step for i in range(len(lines))]
    raise ValueError("Copy does not fit without truncation: " + text)


def text(canvas: Image.Image, value: str, face: Path, box: tuple[int,int,int,int],
         preferred: int, minimum: int, max_lines: int=2, color=INK,
         forced_lines: list[str] | None = None) -> dict:
    font,lines,ys = fit(value,face,box,preferred,minimum,max_lines,forced_lines)
    draw=ImageDraw.Draw(canvas)
    for line,y in zip(lines,ys):
        bbox=font.getbbox(line)
        glyph=font.getmask(line,mode='L')
        opaque=Image.frombytes('L',glyph.size,bytes(glyph)).point(lambda a:255 if a>=100 else 0)
        ink=opaque.getbbox()
        assert ink is not None,'Text must have visible ink'
        # Optical left edge: varying glyph sidebearings must not move the
        # visible first pixel away from the common logo/headline/subtitle rail.
        draw.text((box[0]-bbox[0]-ink[0],y-bbox[1]),line,font=font,fill=color)
    return {"copy":value,"lines":lines,"font_size":font.size,"box":list(box),"optical_edge":box[0]}


def wordmark(canvas: Image.Image, src: Path, edge: int) -> None:
    original=Image.open(src).convert("RGBA")
    alpha=original.getchannel("A")
    bounds=alpha.getbbox()
    assert bounds, "Native wordmark must have ink"
    crop=original.crop(bounds)
    target_w=500
    target_h=round(crop.height*target_w/crop.width)
    assert target_w<=crop.width and target_h<=crop.height
    # Preserve native ImageRenderer RGB and opacity, especially the fine vault
    # dial markings in Q; r3 flattened it into a single dark glyph.
    native=crop.resize((target_w,target_h),Image.Resampling.LANCZOS)
    canvas.paste(native,(edge,56),native)

def native_island(src: Image.Image, native_capture: Image.Image) -> Image.Image:
    """Reuse the system cutout from the actual simulator capture, not app UI."""
    assert src.size == native_capture.size == (1206,2622)
    assert all(v < 3 for v in native_capture.getpixel((603,100)))
    mask=Image.new('L',src.size,0)
    mp=mask.load()
    p=native_capture.load()
    for y in range(35,161):
        for x in range(400,806):
            r,g,b=p[x,y]
            # The native top chrome outside the black cutout is #0f0e0d.
            mp[x,y]=max(0,min(255,round((15-max(r,g,b))*255/15)))
    bx=mask.getbbox()
    assert bx and 410<=bx[0]<=420 and 38<=bx[1]<=46 and 785<=bx[2]<=797 and 148<=bx[3]<=157, ('Native system cutout changed; inspect source', bx)
    # A slight edge reflection belongs to the hardware frame, not the app UI.
    rim=ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(5)),mask)
    rim=rim.point(lambda v:round(v*.23))
    result=src.copy()
    result.paste((88,88,89),(0,0,src.width,src.height),rim)
    result.paste(native_capture,(0,0),mask)
    return result


def paste_rounded(canvas: Image.Image, src: Image.Image, box: tuple[int,int,int,int], radius: int,
                  shadow: bool=True, border: int=0, native_mask: Image.Image | None = None) -> None:
    x0,y0,x1,y1=box
    width,height=x1-x0,y1-y0
    assert width>0 and height>0 and x0>=0 and y0>=0 and x1<=SIZE[0] and y1<=SIZE[1]
    assert abs(src.width/src.height-width/height)<0.004, "Source geometry must not be distorted"
    assert width<=src.width and height<=src.height, "Native screenshot must never be upscaled"
    if native_mask is not None:
        assert native_mask.size == src.size
        mask=native_mask.resize((width,height),Image.Resampling.LANCZOS)
    else:
        mask=Image.new("L",(width,height),0)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,width-1,height-1),radius=radius,fill=255)
    src=src.resize((width,height),Image.Resampling.LANCZOS)
    if shadow:
        shadow_layer=Image.new("RGBA",SIZE,(0,0,0,0))
        shadow_mask=Image.new("L",SIZE,0)
        shadow_mask.paste(mask,(x0,y0+14))
        shadow_mask=shadow_mask.filter(ImageFilter.GaussianBlur(21))
        shadow_layer.paste((15,25,35,80),(0,0,SIZE[0],SIZE[1]),shadow_mask)
        canvas.paste(shadow_layer,(0,0),shadow_layer)
    if border:
        ImageDraw.Draw(canvas).rounded_rectangle((x0-border,y0-border,x1+border,y1+border),
                                                  radius=radius+border,fill=(32,32,35))
    canvas.paste(src,(x0,y0),mask)


def dialog_native_mask(src: Image.Image) -> Image.Image:
    """Mask outside the *captured* iOS panel, removing underlying UI text."""
    assert src.size == (960,1314), 'Native dialog crop changed; inspect outline'
    mask=Image.new('L',src.size,0)
    d=ImageDraw.Draw(mask)
    d.rounded_rectangle((0,0,src.width-1,src.height-1),radius=105,fill=255)
    px=src.load()
    for y in range(0,145):
        if y<3:
            d.line((0,y,src.width-1,y),fill=0)
            continue
        def panel(x: int) -> bool:
            r,g,b=px[x,y]
            return 18<=r<=22 and 18<=g<=22 and 17<=b<=21
        left=next((x for x in range(0,180) if all(panel(u) for u in range(x,x+5))),None)
        right=next((x for x in range(src.width-1,src.width-181,-1)
                    if all(panel(u) for u in range(x-4,x+1))),None)
        assert left is not None and right is not None and left<right, (y,left,right)
        d.line((0,y,max(0,left-2),y),fill=0)
        d.line((min(src.width-1,right+2),y,src.width-1,y),fill=0)
    return mask

def detail(canvas: Image.Image, root: Path, spec: dict, manifests: list[dict]) -> None:
    src=photo(root/"screenshots"/spec["source"])
    crop=tuple(spec["crop"])
    assert 0<=crop[0]<crop[2]<=src.width and 0<=crop[1]<crop[3]<=src.height
    box=tuple(spec["box"])
    cropped=src.crop(crop)
    panel=bool(spec.get('system_dialog'))
    mask=dialog_native_mask(cropped) if panel else None
    paste_rounded(canvas,cropped,box,26,shadow=True,border=0 if panel else 5,native_mask=mask)
    manifests.append({"source":spec["source"],"native_crop":list(crop),"target_box":list(box),
                      "native_dialog_cutout":panel})


def render(root: Path, output: Path, copy: dict) -> dict:
    assert tuple(copy["canvas"])==SIZE and copy["locale"]=="en-US"
    assert copy['text_edge']>=80 and copy['headline_top']==255 and copy['subtitle_top']==528
    slots=copy["slots"]
    assert len(slots)==10 and len({s["file"] for s in slots})==10
    p,required=native_sources(root,copy)
    native_capture=photo(root/'screenshots/concept-a-swipe.png')
    phone_box=tuple(copy['phone_box'])
    assert phone_box == (180,700,1140,2787)
    background=gradient()
    output.mkdir(parents=True,exist_ok=True)
    result=[]
    for index,slot in enumerate(slots,1):
        assert slot["file"].startswith(f"{index:02}-") and slot["file"].endswith(".png")
        canvas=background.copy()
        edge=copy['text_edge']
        wordmark(canvas,root/"branding/native-wordmark.png",edge)
        headline=text(canvas,slot["headline"],FONT_HEAD,(edge,copy['headline_top'],1254,495),110,82,
                      forced_lines=slot.get('headline_lines'))
        subtitle_box=(edge,copy['subtitle_top'],1254,655)
        try:
            subtitle=text(canvas,slot["subtitle"],FONT_TEXT,subtitle_box,57,42,max_lines=1)
        except ValueError:
            subtitle=text(canvas,slot["subtitle"],FONT_TEXT,subtitle_box,57,42,max_lines=2)
        crops=[]
        full=photo(root/"screenshots"/slot["source"])
        full=native_island(full,native_capture)
        paste_rounded(canvas,full,phone_box,copy['phone_corner_radius'],shadow=True,border=8)
        for spec in slot.get('details',[]):
            detail(canvas,root,spec,crops)
        target=output/slot["file"]
        canvas.save(target,format="PNG",optimize=True,icc_profile=SRGB_ICC)
        with Image.open(target) as im:
            assert im.format=="PNG" and im.size==SIZE and im.mode=="RGB" and "A" not in im.getbands()
            assert im.info.get("icc_profile") == SRGB_ICC, "Explicit sRGB ICC profile required"
        result.append({"file":slot["file"],"sha256":digest(target.read_bytes()),"source":slot["source"],
                       "headline":headline,"subtitle":subtitle,"native_details":crops,
                       "phone_box":list(phone_box),"phone_corner_radius":copy['phone_corner_radius'],
                       "system_cutout_source":"concept-a-swipe.png"})
    for name,ids,width in (("00-overview.jpg",list(range(10)),185),("00-search-preview.jpg",list(range(3)),115)):
        gap=12
        sheet=Image.new("RGB",(gap+(width+gap)*len(ids),round(width*SIZE[1]/SIZE[0])+2*gap),(243,248,252))
        for pos,i in enumerate(ids):
            with Image.open(output/result[i]["file"]) as shot:
                tile=shot.resize((width,round(width*SIZE[1]/SIZE[0])),Image.Resampling.LANCZOS)
                sheet.paste(tile,(gap+pos*(width+gap),gap))
        sheet.save(output/name,quality=93)
    manifest={"status":"VISUAL_PREVIEW_NOT_STORE_READY","locale":copy["locale"],"canvas":list(SIZE),
              "provenance_sha256":digest((root/"capture_provenance.json").read_bytes()),
              "capture_commit":p["commit"],"workflow_run":p["workflow_run"],"run_attempt":p["run_attempt"],
              "native_inputs":required,"outputs":result}
    (output/"preview-manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    return manifest


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--copy",type=Path,default=COPY)
    args=parser.parse_args()
    manifest=render(args.source,args.output,json.loads(args.copy.read_text(encoding="utf-8")))
    print("PREVIEW_RENDER_PASS",len(manifest["outputs"]),"PNG",SIZE,"RGB","NO_ALPHA")
