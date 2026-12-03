#!/usr/bin/env python
"""HarfBuzz + FreeType marketing text for RGB Pillow canvases without RAQM.

Use render_localized_text(canvas, value, locale, box, preferred, minimum,
                          role="headline", forced_lines=[...]). Coordinates are
half-open (left, top, right, bottom). The function draws only inside ``box``
and returns a layout receipt. It does not modify or import the Store renderer.

Requires Pillow, uharfbuzz, freetype-py, fonttools and python-bidi. Font files
are intentionally explicit: absent font files and unsupported characters fail
closed rather than drawing .notdef/tofu. An optional --self-test writes samples
and a separate contact sheet into the specified evidence directory.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import argparse
import json
import unicodedata

import freetype
import uharfbuzz as hb
from bidi import algorithm as bidi
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw


ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = Path("C:/Windows/Fonts")
PM_DIR = ROOT / "PhotoMaid/Resources/Fonts"
URDU_FONT = ROOT / "app-store/concepts/A/fonts/NotoNastaliqUrdu[wght].ttf"
JOINERS = frozenset("\u200c\u200d")
# Directional arrows represent the source gesture, not a localized mirror.
ARROWS = frozenset(chr(n) for n in range(0x2190, 0x2200))


class GlyphCoverageError(ValueError):
    """A source character or shaped glyph has no real glyph in the selected font."""


@dataclass(frozen=True)
class FontFile:
    path: Path
    index: int = 0
    weight: int = 400


@dataclass(frozen=True)
class LocaleFonts:
    headline: FontFile
    subtitle: FontFile
    fallback_headline: FontFile
    fallback_subtitle: FontFile
    brand_headline: FontFile
    brand_subtitle: FontFile
    direction: str


@dataclass(frozen=True)
class Glyph:
    font: FontFile
    gid: int
    x: int                          # ink left, relative to line origin
    y: int                          # ink top, relative to baseline
    image: Image.Image              # cropped, antialiased FT L mask


@dataclass(frozen=True)
class ShapedLine:
    value: str
    glyphs: tuple[Glyph, ...]
    ink: tuple[int, int, int, int]   # relative to line origin/baseline
    advance: float
    faces: tuple[FontFile, ...]
    visual_runs: tuple[tuple[str, str], ...]  # original substrings, direction


@dataclass(frozen=True)
class Layout:
    value: str
    locale: str
    role: str
    lines: tuple[ShapedLine, ...]
    size: int
    box: tuple[int, int, int, int]
    direction: str
    placements: tuple[tuple[int, int], ...]  # origin x, baseline y
    ink_bbox: tuple[int, int, int, int]

    def draw(self, canvas: Image.Image, color: tuple[int, int, int] = (28, 25, 22)) -> dict:
        if canvas.mode != "RGB":
            raise ValueError("The destination canvas must be RGB")
        if len(color) != 3 or any(not isinstance(v, int) or not 0 <= v <= 255 for v in color):
            raise ValueError("color must be an RGB integer triple")
        left, top, right, bottom = self.box
        if not (0 <= left < right <= canvas.width and 0 <= top < bottom <= canvas.height):
            raise ValueError("Text box must be completely inside the canvas")
        for line, (origin_x, baseline) in zip(self.lines, self.placements):
            for glyph in line.glyphs:
                x, y = origin_x + glyph.x, baseline + glyph.y
                width, height = glyph.image.size
                if not (left <= x < x + width <= right and top <= y < y + height <= bottom):
                    raise AssertionError("A glyph would clip against the text box")
                canvas.paste(color, (x, y, x + width, y + height), glyph.image)
        return self.receipt()

    def receipt(self) -> dict:
        return {
            "copy": self.value, "lines": [line.value for line in self.lines],
            "font_size": self.size, "box": list(self.box), "direction": self.direction,
            "optical_edge": self.box[2] if self.direction == "rtl" else self.box[0],
            "ink_bbox": list(self.ink_bbox), "role": self.role,
            "faces": [{"path": str(face.path), "index": face.index, "weight": face.weight} for face in
                      dict.fromkeys(face for line in self.lines for face in line.faces)],
            "visual_runs": [[{"source": value, "direction": direction}
                             for value, direction in line.visual_runs] for line in self.lines],
            "glyph_count": sum(len(line.glyphs) for line in self.lines),
        }


def locale_fonts(locale: str) -> LocaleFonts:
    """Explicit locale/script defaults; an unknown script must pass coverage QA."""
    if not locale or not isinstance(locale, str):
        raise ValueError("A nonempty locale is required")
    tag = locale.lower().replace("_", "-")
    lang = tag.split("-")[0]
    seg_bold = FontFile(FONT_DIR / "segoeuib.ttf")
    seg_normal = FontFile(FONT_DIR / "segoeui.ttf")
    pm_bold = FontFile(PM_DIR / "PMDisplay-Bold.ttf")
    pm_normal = FontFile(PM_DIR / "PMText-Medium.ttf")
    direction = "rtl" if lang in {"ar", "he", "fa", "ur", "ps", "yi"} else "ltr"
    if lang == "zh":
        traditional = "hant" in tag or any(x in tag.split("-") for x in ("tw", "hk", "mo"))
        head = FontFile(FONT_DIR / ("msjhbd.ttc" if traditional else "msyhbd.ttc"))
        sub = FontFile(FONT_DIR / ("msjhbd.ttc" if traditional else "msyh.ttc"))
    elif lang == "ja":
        head = sub = FontFile(FONT_DIR / "YuGothB.ttc")
    elif lang == "ko":
        head, sub = FontFile(FONT_DIR / "malgunbd.ttf"), FontFile(FONT_DIR / "malgun.ttf")
    elif lang == "th":
        head = sub = FontFile(FONT_DIR / "LeelaUIb.ttf")
    elif lang in {"hi", "bn", "as", "gu", "mr", "ne", "or", "pa", "ta", "te", "kn", "ml"}:
        head, sub = FontFile(FONT_DIR / "Nirmala.ttc", 1), FontFile(FONT_DIR / "Nirmala.ttc", 0)
    elif lang == "ur":
        head, sub = FontFile(URDU_FONT, 0, 700), FontFile(URDU_FONT, 0, 400)
    elif lang in {"ar", "he", "fa", "ps", "yi", "ru", "uk", "bg", "mk", "sr", "el"}:
        head, sub = seg_bold, seg_normal
    else:
        head, sub = pm_bold, pm_normal
    return LocaleFonts(head, sub, seg_bold, seg_normal, pm_bold, pm_normal, direction)


@lru_cache(maxsize=40)
def _font_bytes(font: FontFile) -> bytes:
    return font.path.read_bytes()


@lru_cache(maxsize=40)
def _cmap(font: FontFile) -> frozenset[int]:
    tt = TTFont(str(font.path), fontNumber=font.index, lazy=True)
    try:
        cmap = tt.getBestCmap()
        if cmap is None:
            raise GlyphCoverageError(f"Font has no Unicode cmap: {font.path}#{font.index}")
        return frozenset(cmap)
    finally:
        tt.close()


@lru_cache(maxsize=240)
def _ft_face(font: FontFile, size: int) -> freetype.Face:
    face = freetype.Face(str(font.path), index=font.index)
    if font.path == URDU_FONT:
        face.set_var_design_coords((font.weight,))
    face.set_pixel_sizes(0, size)
    return face


@lru_cache(maxsize=240)
def _hb_font(font: FontFile, size: int) -> hb.Font:
    face = hb.Face(_font_bytes(font), font.index)
    hfont = hb.Font(face)
    hb.ot_font_set_funcs(hfont)
    hfont.scale = (size * 64, size * 64)
    hfont.ppem = (size, size)
    if font.path == URDU_FONT:
        hfont.set_variations({"wght": float(font.weight)})
    return hfont


@lru_cache(maxsize=8192)
def _covers(font: FontFile, codepoint: int) -> bool:
    return codepoint in _cmap(font) and _ft_face(font, 20).get_char_index(codepoint) != 0


def _is_virama(char: str) -> bool:
    return any(name in unicodedata.name(char, "") for name in ("VIRAMA", "HALANT"))


def _clusters(value: str) -> list[tuple[int, int]]:
    """Keep marks, viramas and joiners with their base for font fallback."""
    clusters: list[tuple[int, int]] = []
    for index, char in enumerate(value):
        if clusters and (unicodedata.category(char).startswith("M") or char in JOINERS
                         or value[index - 1] in JOINERS or _is_virama(value[index - 1])):
            start, _ = clusters[-1]
            clusters[-1] = start, index + 1
        else:
            clusters.append((index, index + 1))
    return clusters


def _bidi_levels(value: str, direction: str) -> list[int]:
    """Resolve logical levels without visually reversing characters before HB."""
    storage = bidi.get_empty_storage()
    storage["base_level"] = 1 if direction == "rtl" else 0
    storage["base_dir"] = direction[0].upper()
    bidi.get_embedding_levels(value, storage)
    for index, record in enumerate(storage["chars"]):
        record["source_index"] = index
    bidi.explicit_embed_and_overrides(storage)
    bidi.resolve_weak_types(storage)
    bidi.resolve_neutral_types(storage, False)
    bidi.resolve_implicit_levels(storage, False)
    bidi.reorder_resolved_levels(storage, False)  # includes L1 trailing-space reset
    by_index = {row["source_index"]: row["level"] for row in storage["chars"]}
    levels = []
    for index, char in enumerate(value):
        if index in by_index:
            levels.append(by_index[index])
        elif char in JOINERS:
            levels.append(levels[-1] if levels else storage["base_level"])
        else:
            raise ValueError(f"Unsupported bidi formatting U+{ord(char):04X}")
    return levels


def _font_per_character(value: str, fonts: LocaleFonts, role: str,
                        brand_phrases: tuple[str, ...]) -> list[FontFile]:
    primary = fonts.headline if role == "headline" else fonts.subtitle
    fallback = fonts.fallback_headline if role == "headline" else fonts.fallback_subtitle
    brand = fonts.brand_headline if role == "headline" else fonts.brand_subtitle
    brand_positions: set[int] = set()
    for phrase in brand_phrases:
        if not phrase:
            raise ValueError("Empty brand phrase")
        start = 0
        while (position := value.find(phrase, start)) != -1:
            brand_positions.update(range(position, position + len(phrase)))
            start = position + len(phrase)
    result: list[FontFile | None] = [None] * len(value)
    for start, end in _clusters(value):
        cluster = value[start:end]
        candidates = ((brand,) if all(i in brand_positions for i in range(start, end)) else ())
        candidates += (primary, fallback)
        usable = [ord(c) for c in cluster if c not in JOINERS]
        choice = next((font for font in dict.fromkeys(candidates)
                       if all(_covers(font, cp) for cp in usable)), None)
        if choice is None:
            missing = " ".join(f"U+{ord(c):04X}" for c in cluster)
            raise GlyphCoverageError(f"No full-cluster glyph coverage for {missing} in {role}/{cluster!r}")
        for i in range(start, end):
            result[i] = choice
    return [font for font in result if font is not None]


@lru_cache(maxsize=8192)
def _glyph_mask(font: FontFile, size: int, gid: int) -> tuple[Image.Image, int, int]:
    face = _ft_face(font, size)
    face.load_glyph(gid, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_TARGET_NORMAL)
    slot = face.glyph
    bitmap = slot.bitmap
    width, height, pitch = bitmap.width, bitmap.rows, bitmap.pitch
    if not width or not height:
        return Image.new("L", (0, 0)), slot.bitmap_left, slot.bitmap_top
    if bitmap.pixel_mode != freetype.FT_PIXEL_MODE_GRAY or bitmap.num_grays != 256:
        raise ValueError("Unsupported non-grayscale FreeType glyph; no silent tofu/color fallback")
    raw = bytes(bitmap.buffer)
    stride = abs(pitch)
    if stride < width or len(raw) < stride * height:
        raise ValueError("Invalid FreeType glyph bitmap pitch")
    rows = [raw[i * stride:i * stride + width] for i in range(height)]
    if pitch < 0:
        rows.reverse()
    mask = Image.frombytes("L", (width, height), b"".join(rows))
    ink = mask.getbbox()
    if ink is None:
        return Image.new("L", (0, 0)), slot.bitmap_left, slot.bitmap_top
    return mask.crop(ink), slot.bitmap_left + ink[0], slot.bitmap_top - ink[1]


def _visual_runs(value: str, levels: list[int], choices: list[FontFile]) -> list[tuple[str, int, FontFile]]:
    runs: list[tuple[str, int, FontFile]] = []
    start = 0
    for index in range(1, len(value) + 1):
        if index == len(value) or (levels[index] != levels[start] or choices[index] != choices[start]
                                   or (value[index] in ARROWS) != (value[start] in ARROWS)):
            runs.append((value[start:index], levels[start], choices[start]))
            start = index
    # Unicode bidi L2: reverse each maximal sequence from high to low odd level.
    odd = [level for _, level, _ in runs if level & 1]
    if odd:
        for level in range(max(item[1] for item in runs), min(odd) - 1, -1):
            pos = 0
            while pos < len(runs):
                if runs[pos][1] < level:
                    pos += 1
                    continue
                end = pos + 1
                while end < len(runs) and runs[end][1] >= level:
                    end += 1
                runs[pos:end] = reversed(runs[pos:end])
                pos = end
    return runs


def _shape_line(value: str, locale: str, direction: str, size: int,
                fonts: LocaleFonts, role: str, brand_phrases: tuple[str, ...]) -> ShapedLine:
    levels = _bidi_levels(value, direction)
    choices = _font_per_character(value, fonts, role, brand_phrases)
    runs = _visual_runs(value, levels, choices)
    glyphs: list[Glyph] = []
    seen: list[FontFile] = []
    visual: list[tuple[str, str]] = []
    pen = 0  # 26.6; no cumulative per-glyph pixel rounding
    for source, level, font in runs:
        run_direction = "ltr" if all(char in ARROWS for char in source) else ("rtl" if level & 1 else "ltr")
        visual.append((source, run_direction))
        if font not in seen:
            seen.append(font)
        buffer = hb.Buffer()
        buffer.add_str(source)
        buffer.guess_segment_properties()
        buffer.direction = run_direction
        buffer.language = locale
        hb.shape(_hb_font(font, size), buffer)
        if not buffer.glyph_infos and any(char not in JOINERS for char in source):
            raise GlyphCoverageError(f"HarfBuzz returned no glyphs for {source!r}")
        for info, position in zip(buffer.glyph_infos, buffer.glyph_positions):
            if info.codepoint == 0:
                raise GlyphCoverageError(f"HarfBuzz .notdef for {source!r} in {font.path}#{font.index}")
            bitmap, left, top = _glyph_mask(font, size, info.codepoint)
            if bitmap.width and bitmap.height:
                # y_offset points up in HB and bitmap_top points up in FreeType.
                x = round((pen + position.x_offset) / 64) + left
                y = -round(position.y_offset / 64) - top
                glyphs.append(Glyph(font, info.codepoint, x, y, bitmap))
            pen += position.x_advance
    if not glyphs:
        raise ValueError("Text must contain visible ink")
    x0 = min(g.x for g in glyphs)
    y0 = min(g.y for g in glyphs)
    x1 = max(g.x + g.image.width for g in glyphs)
    y1 = max(g.y + g.image.height for g in glyphs)
    return ShapedLine(value, tuple(glyphs), (x0, y0, x1, y1), pen / 64,
                      tuple(seen), tuple(visual))


def _line_variants(value: str, max_lines: int, forced_lines: list[str] | tuple[str, ...] | None,
                   brand_phrases: tuple[str, ...]) -> list[tuple[str, ...]]:
    if max_lines not in (1, 2):
        raise ValueError("max_lines must be one or two")
    if not value or "\n" in value or "\r" in value:
        raise ValueError("Use nonempty text and explicit forced_lines, not embedded newlines")
    if "\ufffd" in value:
        raise GlyphCoverageError("Source contains U+FFFD replacement/tofu marker")
    if any(unicodedata.category(c) == "Cc" or
           (unicodedata.category(c) == "Cf" and c not in JOINERS) for c in value):
        raise ValueError("Control and bidi formatting characters are not accepted")
    if forced_lines is not None:
        lines = tuple(forced_lines)
        if not 1 <= len(lines) <= max_lines or any(not s or s != s.strip() for s in lines):
            raise ValueError("Forced lines must be nonempty, trimmed and within max_lines")
        if "".join(lines) != value and " ".join(lines) != value:
            raise ValueError("Forced lines must preserve the exact source text (apart from one break space)")
        return [lines]
    variants: list[tuple[str, ...]] = [(value,)]
    if max_lines == 2:
        protected = []
        for phrase in brand_phrases:
            if not phrase:
                raise ValueError("Empty brand phrase")
            offset = 0
            while (position := value.find(phrase, offset)) != -1:
                protected.append((position, position + len(phrase)))
                offset = position + len(phrase)
        for start, end in _clusters(value)[:-1]:
            if end >= len(value) or any(a < end < b for a, b in protected):
                continue
            if value[end] == " " and end + 1 < len(value):
                first, second = value[:end], value[end + 1:]
            elif ("CJK UNIFIED IDEOGRAPH" in unicodedata.name(value[end - 1], "") or
                  "CJK UNIFIED IDEOGRAPH" in unicodedata.name(value[end], "") or
                  any("KATAKANA" in unicodedata.name(c, "") or
                      "HIRAGANA" in unicodedata.name(c, "") or
                      "HANGUL SYLLABLE" in unicodedata.name(c, "")
                      for c in (value[end - 1], value[end]))):
                first, second = value[:end], value[end:]
            else:
                continue
            if first and second and first == first.strip() and second == second.strip():
                variants.append((first, second))
    return variants


def layout_text(value: str, locale: str, box: tuple[int, int, int, int], preferred: int,
                minimum: int, *, role: str = "headline", max_lines: int = 2,
                forced_lines: list[str] | tuple[str, ...] | None = None,
                brand_phrases: tuple[str, ...] = ("GaleriQ Pro",), line_gap: int = 7) -> Layout:
    """Fit real shaped ink and advances; reduce size or fail, never truncate."""
    if role not in ("headline", "subtitle"):
        raise ValueError("role must be headline or subtitle")
    if not (isinstance(preferred, int) and isinstance(minimum, int) and 1 <= minimum <= preferred):
        raise ValueError("Invalid font-size range")
    if not (isinstance(box, (tuple, list)) and len(box) == 4 and
            all(isinstance(n, int) for n in box) and box[0] < box[2] and box[1] < box[3]):
        raise ValueError("Invalid half-open text box")
    if line_gap < 0:
        raise ValueError("line_gap must be nonnegative")
    variants = _line_variants(value, max_lines, forced_lines, brand_phrases)
    fonts = locale_fonts(locale)
    width, height = box[2] - box[0], box[3] - box[1]
    if forced_lines is not None:
        groups = [variants]
    else:
        # Prefer phrase/word boundaries to a larger but awkward split inside
        # Korean words or between CJK characters; keep the brand indivisible.
        single = variants[:1]
        spaced = [v for v in variants[1:] if " ".join(v) == value]
        cjk = [v for v in variants[1:] if "".join(v) == value]
        if locale.lower().split("-")[0] == "ko" and spaced:
            cjk = []  # do not break a Korean word into isolated syllables
        if role == "subtitle" and spaced:
            groups = [single, spaced, cjk]
        elif spaced:
            groups = [single + spaced, cjk]
        else:
            groups = [single + cjk]
    for group in groups:
        for size in range(preferred, minimum - 1, -1):
            possible = []
            for lines in group:
                shaped = tuple(_shape_line(line, locale, fonts.direction, size, fonts, role, brand_phrases)
                               for line in lines)
                if any(line.ink[2] - line.ink[0] > width or line.advance > width + 0.5 for line in shaped):
                    continue
                faces = {face for line in shaped for face in line.faces}
                # FreeType's nominal line height can leave tall-script marks
                # closer than the requested optical gap. Use actual shaped ink
                # bounds to guarantee that gap without rejecting a valid fit.
                native_step = max(round(_ft_face(face, size).size.height / 64) for face in faces) + line_gap
                ink_step = max((shaped[i].ink[3] - shaped[i + 1].ink[1] + line_gap
                                for i in range(len(shaped) - 1)), default=0)
                step = max(native_step, ink_step)
                min_y = min(line.ink[1] + i * step for i, line in enumerate(shaped))
                max_y = max(line.ink[3] + i * step for i, line in enumerate(shaped))
                if max_y - min_y > height:
                    continue
                balance = (abs((shaped[0].ink[2] - shaped[0].ink[0]) -
                               (shaped[-1].ink[2] - shaped[-1].ink[0]))
                           if len(shaped) == 2 else width * 0.38)
                possible.append((balance, shaped, step, min_y))
            if possible:
                _, shaped, step, min_y = min(possible, key=lambda item: item[0])
                baseline = box[1] - min_y
                placed = []
                glyphs_absolute = []
                for i, line in enumerate(shaped):
                    # Align *visible ink*, not a font's varying side bearing.
                    x = (box[2] - line.ink[2]) if fonts.direction == "rtl" else (box[0] - line.ink[0])
                    y = baseline + i * step
                    placed.append((x, y))
                    glyphs_absolute.extend((x + g.x, y + g.y, x + g.x + g.image.width,
                                            y + g.y + g.image.height) for g in line.glyphs)
                ink = (min(g[0] for g in glyphs_absolute), min(g[1] for g in glyphs_absolute),
                       max(g[2] for g in glyphs_absolute), max(g[3] for g in glyphs_absolute))
                if not (box[0] <= ink[0] < ink[2] <= box[2] and
                        box[1] <= ink[1] < ink[3] <= box[3]):
                    raise AssertionError("Internal text layout escaped its box")
                return Layout(value, locale, role, shaped, size, tuple(box), fonts.direction,
                              tuple(placed), ink)
    raise ValueError(f"Text does not fit without truncation at {minimum}px: {value!r}")


def render_localized_text(canvas: Image.Image, value: str, locale: str,
                          box: tuple[int, int, int, int], preferred: int, minimum: int,
                          *, role: str = "headline", max_lines: int = 2,
                          forced_lines: list[str] | tuple[str, ...] | None = None,
                          brand_phrases: tuple[str, ...] = ("GaleriQ Pro",),
                          color: tuple[int, int, int] = (28, 25, 22)) -> dict:
    """Lay out and draw a localized headline/subtitle on an RGB PIL image."""
    layout = layout_text(value, locale, box, preferred, minimum, role=role,
                         max_lines=max_lines, forced_lines=forced_lines,
                         brand_phrases=brand_phrases)
    return layout.draw(canvas, color)


def _self_test(output: Path) -> None:
    """Generate independent, decoded sample images and strict negative controls."""
    output.mkdir(parents=True, exist_ok=True)
    samples = {
        "ar": ("صورك، قرارك", ["صورك،", "قرارك"], "نظّم صورك مع GaleriQ Pro"),
        "he": ("התמונות שלך, הבחירה שלך", ["התמונות שלך,", "הבחירה שלך"], "סדרו תמונות עם GaleriQ Pro"),
        "hi": ("तस्वीरें, आपके फैसले", ["तस्वीरें,", "आपके फैसले"], "GaleriQ Pro के साथ तस्वीरें सजाएँ"),
        "bn": ("আপনার ছবি, আপনার সিদ্ধান্ত", ["আপনার ছবি,", "আপনার সিদ্ধান্ত"], "GaleriQ Pro দিয়ে ছবি সাজান"),
        "zh-Hans": ("照片由你做主", ["照片", "由你做主"], "用 GaleriQ Pro 整理照片"),
        "ja": ("写真はあなたが決める", ["写真は", "あなたが決める"], "GaleriQ Pro で写真を整理"),
        "ko": ("사진은 원하는 대로", ["사진은", "원하는 대로"], "GaleriQ Pro로 사진을 정리하세요"),
        "th": ("รูปของคุณ คุณเลือกเอง", ["รูปของคุณ", "คุณเลือกเอง"], "จัดรูปภาพด้วย GaleriQ Pro"),
        "ru": ("Ваши фото — ваш выбор", ["Ваши фото —", "ваш выбор"], "Наведите порядок с GaleriQ Pro"),
    }
    receipts = []
    sheet = Image.new("RGB", (1320, 3 * 296), (239, 244, 247))
    for index, (locale, (headline, semantic_lines, subtitle)) in enumerate(samples.items()):
        panel = Image.new("RGB", (1320, 660), (228, 240, 249))
        headline_box = (80, 92, 1254, 343)
        subtitle_box = (80, 410, 1254, 560)
        heading = render_localized_text(panel, headline, locale, headline_box, 110, 42,
                                        forced_lines=semantic_lines)
        caption = render_localized_text(panel, subtitle, locale, subtitle_box, 58, 35,
                                        role="subtitle", max_lines=2)
        assert heading["lines"] == semantic_lines
        assert caption["copy"] == subtitle and heading["copy"] == headline
        assert heading["direction"] == caption["direction"]
        for report, box in ((heading, headline_box), (caption, subtitle_box)):
            ink = report["ink_bbox"]
            assert box[0] <= ink[0] < ink[2] <= box[2] and box[1] <= ink[1] < ink[3] <= box[3]
            assert (ink[2] == box[2]) if report["direction"] == "rtl" else (ink[0] == box[0])
        allowed = Image.new("L", panel.size, 0)
        permitted = ImageDraw.Draw(allowed)
        for x0, y0, x1, y1 in (headline_box, subtitle_box):
            permitted.rectangle((x0, y0, x1 - 1, y1 - 1), fill=255)
        changed = ImageChops.difference(panel, Image.new("RGB", panel.size, (228, 240, 249)))
        assert ImageChops.subtract(changed.convert("L"), allowed).getbbox() is None
        path = output / f"sample-{locale}.png"
        panel.save(path)
        with Image.open(path) as decoded:
            decoded.load()  # full pixel decode, not just PNG header
            assert decoded.format == "PNG" and decoded.mode == "RGB" and decoded.size == panel.size
            assert ImageChops.difference(decoded, Image.new("RGB", panel.size, (228, 240, 249))).getbbox()
            tile = decoded.resize((420, 210), Image.Resampling.LANCZOS)
            x, y = (index % 3) * 440 + 10, (index // 3) * 296 + 46
            sheet.paste(tile, (x, y))
        ImageDraw.Draw(sheet).text(((index % 3) * 440 + 12, (index // 3) * 296 + 12),
                                   locale, fill=(28, 25, 22))  # Latin labels only; not sample text
        receipts.append({"locale": locale, "path": str(path), "headline": heading, "subtitle": caption})
        print("PASS", locale, "heading", heading["font_size"], "caption", caption["font_size"],
              "lines", len(heading["lines"]), len(caption["lines"]))
    contact = output / "locale-font-contact-sheet.png"
    sheet.save(contact)
    with Image.open(contact) as decoded:
        decoded.load()
        assert decoded.size == sheet.size and decoded.mode == "RGB" and decoded.format == "PNG"

    # Isolated arrow must retain its original cmap glyph, even in an RTL run.
    seg = locale_fonts("ar").headline
    shaped = _shape_line("صور ← هنا", "ar", "rtl", 55, locale_fonts("ar"), "headline", ())
    arrow = next(run for run in shaped.visual_runs if run[0] == "←")
    assert arrow[1] == "ltr"
    arrow_gid = _ft_face(seg, 55).get_char_index(ord("←"))
    assert any(g.gid == arrow_gid for g in shaped.glyphs)
    # A real size reduction, and rejection rather than cropping/replacement.
    reduced = layout_text("GaleriQ Pro", "ar", (0, 0, 310, 90), 86, 20, max_lines=1)
    assert reduced.size < 86 and reduced.ink_bbox[2] <= 310
    cjk_wrap = layout_text("用 GaleriQ Pro 整理照片", "zh-Hans", (0, 0, 280, 150),
                           58, 35, role="subtitle")
    ko_wrap = layout_text("GaleriQ Pro로 사진을 정리하세요", "ko", (0, 0, 320, 150),
                          58, 35, role="subtitle")
    assert [line.value for line in cjk_wrap.lines] == ["用 GaleriQ Pro", "整理照片"]
    assert [line.value for line in ko_wrap.lines] == ["GaleriQ Pro로", "사진을 정리하세요"]
    try:
        layout_text("GaleriQ Pro", "en-US", (0, 0, 10, 10), 80, 20, max_lines=1)
    except ValueError:
        pass
    else:
        raise AssertionError("Unfittable text was accepted")
    for invalid in ("\U0001f9ea", "\ufffd"):
        try:
            layout_text(invalid, "hi", (0, 0, 100, 100), 60, 20)
        except GlyphCoverageError:
            pass
        else:
            raise AssertionError("Missing glyph incorrectly accepted")
    try:
        layout_text("A B", "en-US", (0, 0, 800, 200), 40, 20,
                    forced_lines=["A", "C"])
    except ValueError:
        pass
    else:
        raise AssertionError("Changed forced-line source incorrectly accepted")
    (output / "sample-receipts.json").write_text(json.dumps(receipts, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")
    print("PASS", len(receipts), "decoded PNG samples; contact", str(contact),
          "; missing-glyph/forced-break/fit/arrow negative controls PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", type=Path, metavar="EVIDENCE_DIR")
    args = parser.parse_args()
    if args.self_test is None:
        parser.error("Specify --self-test EVIDENCE_DIR, or import render_localized_text")
    _self_test(args.self_test)
