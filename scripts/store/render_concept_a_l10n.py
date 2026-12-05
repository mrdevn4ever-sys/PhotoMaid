#!/usr/bin/env python3
"""Konzept A – lokalisierte Store-Bilder (1320 × 2868) im freigegebenen r5-Layout.

Eingaben
  --raw      Ordner mit je App-Sprache einem Unterordner `<sprache>/` voller echter Simulator-Screenshots
             (1206 × 2622, iPhone 17 Pro) aus `AppStoreCaptureTests.test07ConceptALocalized`.
  --copy     app-store/concepts/A/locales/r5-copy-50.json (Überschriften/Untertitel je Store-Locale).
  --master   app-store/concepts/A/r5/en-US (freigegebene englische Bilder; Quelle für en-US/en-GB/en-CA
             und – mit neu gesetztem Textband – für en-AU).
  --out      Zielordner; je Store-Locale `<locale>/01-…png` bis `10-…png`.

Regeln: App-UI wird nie nachgezeichnet, nur echte Screenshots werden eingesetzt (nie hochskaliert, nie verzerrt).
Bild 3 außerhalb von Englisch = Variante 3b (Papierkorb der App, ohne iOS-Dialog). Texte fallen nie auf
Ersatzkästchen zurück: fehlt einer Schrift ein Zeichen, bricht das Skript ab. RTL (ar, he, ur) rechtsbündig.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageCms, ImageDraw, ImageFilter, ImageFont, features

ROOT = Path(__file__).resolve().parents[2]
SIZE = (1320, 2868)
INK = (28, 25, 22)
EDGE = 96
HEAD_BOX = (255, 495)       # y-Bereich der Überschrift (wie r5)
SUB_BOX = (528, 655)        # y-Bereich des Untertitels (wie r5)
TEXT_BAND = 690             # oberhalb davon nur Hintergrund, Logo und Text
PHONE_BOX = (180, 700, 1140, 2787)
PHONE_RADIUS = 94
SCREEN = (1206, 2622)
ISLAND = (415, 42, 791, 152)
FORBIDDEN = re.compile(r"\bfree\b|freely|gratis|kostenlos|photomaid", re.I)
SRGB_ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
RTL = {"ar", "he", "ur"}
ENGLISH_MASTER = {"en-US", "en-GB", "en-CA"}

PM = ROOT / "PhotoMaid/Resources/Fonts"
PM_HEAD, PM_TEXT = PM / "PMDisplay-Bold.ttf", PM / "PMText-Medium.ttf"
# Schriftfamilien je Sprache (fontconfig-Namen; auf dem Runner per apt fonts-noto-*).
SCRIPT_FONT = {
    "ar": "Noto Sans Arabic", "he": "Noto Sans Hebrew", "ur": "Noto Nastaliq Urdu",
    "hi": "Noto Sans Devanagari", "mr": "Noto Sans Devanagari", "bn": "Noto Sans Bengali",
    "pa": "Noto Sans Gurmukhi", "gu": "Noto Sans Gujarati", "kn": "Noto Sans Kannada",
    "ml": "Noto Sans Malayalam", "or": "Noto Sans Oriya", "ta": "Noto Sans Tamil", "te": "Noto Sans Telugu",
    "th": "Noto Sans Thai", "ja": "Noto Sans CJK JP", "ko": "Noto Sans CJK KR",
    "zh-Hans": "Noto Sans CJK SC", "zh-Hant": "Noto Sans CJK TC",
    "el": "Noto Sans", "ru": "Noto Sans", "uk": "Noto Sans", "vi": "Noto Sans",
}
RAQM_LANG = {"zh-Hans": "zh-Hans", "zh-Hant": "zh-Hant", "pt-BR": "pt", "pt-PT": "pt", "nb": "nb"}

# Rohscreens je Bild (Dateinamen aus dem Aufnahmetest).
RAW = {
    1: "concept-a-swipe.png", 2: "concept-a-large-files.png", 3: "concept-a-trash.png", 4: "vault-media.png",
    5: "concept-a-later.png", 6: "concept-a-months.png", 7: "concept-a-similar.png", 8: "concept-a-collage.png",
    9: "concept-a-editor.png", 10: "concept-a-games.png",
}
DUPLICATES = "concept-a-duplicates.png"
# Vergrößerte Ausschnitte wie r5 (Bild 2) bzw. Variante 3b (Bild 3, Papierkorb-Kopf).
DETAILS_2 = [(RAW[2], (48, 850, 1158, 1662), (120, 1110, 1200, 1900)),
             (DUPLICATES, (48, 1616, 1158, 2085), (120, 1900, 1200, 2356))]
TRASH_HEAD = ((0, 330, 1206, 755), (120, 925, 1200, 1306))


def fail(message: str) -> None:
    raise SystemExit("FAIL: " + message)


# Mitgelieferte Schriften statt fontconfig: Noto Sans Oriya 2.0 (Ubuntu fonts-noto-core) formt Reph + i-Matra
# („ପରାମର୍ଶିତ“) und Ra-Phala mit i („ସ୍କ୍ରି“) falsch; 2.007 aus google/fonts (Herkunft: scripts/store/fonts/README.md).
VENDORED = {"Noto Sans Oriya": ROOT / "scripts/store/fonts/NotoSansOriya[wdth,wght].ttf"}
WEIGHT = {"Regular": 400, "Medium": 500, "Bold": 700}


@lru_cache(None)
def font_file(family: str, style: str) -> tuple[Path, int]:
    """Exakte Schriftdatei (+ Index in .ttc) über fontconfig; kein stiller Rückfall auf eine andere Familie."""
    if family in VENDORED:
        from fontTools.varLib import instancer
        tag = hashlib.sha256(VENDORED[family].read_bytes()).hexdigest()[:12]
        target = Path(tempfile.gettempdir()) / "concept-a-fonts" / f"{family.replace(' ', '')}-{style}-{tag}.ttf"
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            instancer.instantiateVariableFont(TTFont(str(VENDORED[family])), {"wght": WEIGHT[style], "wdth": 100},
                                              inplace=False).save(str(target))
        return target, 0
    out = subprocess.run(["fc-match", "-f", "%{file}|%{index}|%{family}", f"{family}:style={style}"],
                         capture_output=True, text=True)
    file, index, families = (out.stdout.split("|") + ["", "", ""])[:3]
    path = Path(file.strip())
    if out.returncode or not path.exists() or family.lower() not in [f.strip().lower() for f in families.split(",")]:
        fail(f"Schrift nicht installiert: {family} {style} (fontconfig: {families.strip() or '–'})")
    return path, int(index or 0)


Font = tuple  # (Path, index)


@lru_cache(None)
def cmap(font: Font) -> frozenset[int]:
    path, index = font
    return frozenset(TTFont(str(path), fontNumber=index, lazy=True).getBestCmap().keys())


@lru_cache(None)
def face(font: Font, size: int) -> ImageFont.FreeTypeFont:
    path, index = font
    return ImageFont.truetype(str(path), size, index=index, layout_engine=ImageFont.Layout.RAQM)


def fonts_for(language: str, role: str) -> tuple[Font, Font]:
    """(Hauptschrift, Ersatzschrift für lateinische Einsprengsel/Satzzeichen)."""
    weight = "Bold" if role == "head" else "Medium"
    fallback = font_file("Noto Sans", weight)
    if language in SCRIPT_FONT:
        family = SCRIPT_FONT[language]
        style = weight if family != "Noto Nastaliq Urdu" else ("Bold" if role == "head" else "Regular")
        return font_file(family, style), fallback
    return ((PM_HEAD if role == "head" else PM_TEXT), 0), fallback


# ---------- Text: bidi-Läufe, Schriftwechsel, Formung über RAQM ----------

def runs(text: str, rtl: bool, primary: Font, fallback: Font) -> list[tuple[str, bool, Font]]:
    """Visuell geordnete Teilstücke (Text, rtl, Schrift)."""
    def strong(ch: str) -> str | None:
        b = unicodedata.bidirectional(ch)
        if b in ("R", "AL"):
            return "R"
        if b in ("L", "EN", "AN"):
            return "L"
        return None
    kinds = [strong(c) for c in text]
    para = "R" if rtl else "L"
    resolved = []
    for i, k in enumerate(kinds):
        if k:
            resolved.append(k); continue
        before = next((kinds[j] for j in range(i - 1, -1, -1) if kinds[j]), None)
        after = next((kinds[j] for j in range(i + 1, len(kinds)) if kinds[j]), None)
        resolved.append(before if before and before == after else para)
    # Richtungsläufe in logischer Reihenfolge
    dir_runs: list[tuple[str, str]] = []
    for ch, d in zip(text, resolved):
        if dir_runs and dir_runs[-1][1] == d:
            dir_runs[-1] = (dir_runs[-1][0] + ch, d)
        else:
            dir_runs.append((ch, d))
    pc, fc = cmap(primary), cmap(fallback)
    visual: list[tuple[str, bool, Font]] = []
    ordered = list(reversed(dir_runs)) if rtl else dir_runs
    for chunk, d in ordered:
        pieces: list[tuple[str, Font]] = []
        for ch in chunk:
            cp = ord(ch)
            if ch.isspace() or cp in pc:
                path = primary if (cp in pc or not pieces) else pieces[-1][1]
            elif cp in fc:
                path = fallback
            else:
                fail(f"Zeichen U+{cp:04X} „{ch}“ hat in keiner Schrift eine Glyphe")
            if ch.isspace() and pieces:
                path = pieces[-1][1]
            if pieces and pieces[-1][1] == path:
                pieces[-1] = (pieces[-1][0] + ch, path)
            else:
                pieces.append((ch, path))
        if d == "R":
            pieces.reverse()
        visual.extend((p, d == "R", f) for p, f in pieces)
    return visual


def line_metrics(line: str, language: str, rtl: bool, primary: Font, fallback: Font, size: int):
    parts = runs(line, rtl, primary, fallback)
    lang = RAQM_LANG.get(language, language)
    width, top, bottom = 0.0, 0, 0
    measured = []
    for text, is_rtl, path in parts:
        f = face(path, size)
        direction = "rtl" if is_rtl else "ltr"
        adv = f.getlength(text, direction=direction, language=lang)
        l, t, r, b = f.getbbox(text, anchor="ls", direction=direction, language=lang)
        top, bottom = min(top, t), max(bottom, b)
        measured.append((text, direction, f, adv, l, r))
        width += adv
    first_left = measured[0][4] if measured else 0
    last_right_gap = (measured[-1][3] - measured[-1][5]) if measured else 0
    ink_width = width - first_left - max(0, last_right_gap)
    return measured, width, ink_width, first_left, top, bottom


def place_text(canvas: Image.Image | None, lines: list[str], language: str, role: str, box: tuple[int, int, int, int],
               preferred: int, minimum: int, rtl: bool) -> dict:
    primary, fallback = fonts_for(language, role)
    x0, y0, x1, y1 = box
    pm = primary[0].parent == PM
    for size in range(preferred, minimum - 1, -1):
        rows = [line_metrics(l, language, rtl, primary, fallback, size) for l in lines]
        tops = [r[4] for r in rows]; bottoms = [r[5] for r in rows]
        baselines = [y0 - tops[0]]
        if pm:  # App-Schrift: exakt der r5-Zeilenabstand
            asc, desc = face(primary, size).getmetrics()
            for _ in rows[1:]:
                baselines.append(baselines[-1] + asc + desc + 7)
        else:   # andere Schriften: gleichmäßiger Rhythmus, aber nie überlappende Tinte
            for i in range(1, len(rows)):
                # Nastaliq: Ober- und Unterlängen benachbarter Zeilen dürfen sich wie im Druck leicht verschränken.
                gap = -round(size * 0.22) if "Nastaliq" in primary[0].name else round(size * 0.14)
                step = max(round(size * 1.22), bottoms[i - 1] - tops[i] + gap)
                baselines.append(baselines[-1] + step)
        last_bottom = baselines[-1] + bottoms[-1]
        if max(r[2] for r in rows) <= x1 - x0 and last_bottom <= y1:
            if canvas is not None:
                draw = ImageDraw.Draw(canvas)
                for (measured, width, ink_w, first_left, _, _), baseline in zip(rows, baselines):
                    x = (x1 - ink_w - first_left) if rtl else (x0 - first_left)
                    for text, direction, f, adv, _, _ in measured:
                        draw.text((x, baseline), text, font=f, fill=INK, anchor="ls", direction=direction,
                                  language=RAQM_LANG.get(language, language))
                        x += adv
            return {"lines": lines, "size": size, "font": primary[0].name}
    raise ValueError(f"Text passt nicht ohne Abschneiden ({language}): {' / '.join(lines)}")


def bands(language: str) -> tuple[tuple[int, int], tuple[int, int]]:
    """y-Bereiche (Überschrift, Untertitel). Urdu (Nastaliq, sehr hohe Zeilen) nutzt den Raum bis knapp über dem iPhone."""
    if language == "ur":
        return (205, 515), (540, 690)
    return HEAD_BOX, SUB_BOX


def subtitle(canvas: Image.Image | None, value: str, language: str, rtl: bool, preferred: int = 57) -> dict:
    sub = bands(language)[1]
    box = (66, sub[0], 1224, sub[1]) if rtl else (EDGE, sub[0], 1254, sub[1])
    try:
        return place_text(canvas, [value], language, "text", box, preferred, 38, rtl)
    except ValueError:
        pass
    words = value.split(" ")
    options = [[" ".join(words[:i]), " ".join(words[i:])] for i in range(1, len(words))]
    if len(words) < 3:  # CJK ohne Leerzeichen: an Zeichen teilen
        chars = list(value)
        options += [["".join(chars[:i]), "".join(chars[i:])] for i in range(4, len(chars) - 3)]
    options.sort(key=lambda o: abs(len(o[0]) - len(o[1])))
    for lines in options:
        try:
            return place_text(canvas, lines, language, "text", box, min(46, preferred), 34, rtl)
        except ValueError:
            continue
    raise ValueError(f"Untertitel passt nicht ({language}): {value}")


# ---------- Bild ----------

def gradient() -> Image.Image:
    top, bottom = (224, 239, 249), (234, 244, 251)
    column = Image.new("RGB", (1, SIZE[1]))
    pixels = []
    for y in range(SIZE[1]):
        t = y / (SIZE[1] - 1); t = t * t * (3 - 2 * t)
        pixels.append(tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    column.putdata(pixels)
    return column.resize(SIZE)


def logo_from_master(master: Path) -> tuple[Image.Image, tuple[int, int]]:
    """Echtes App-Logo (VaultDialWordmark) aus dem freigegebenen r5-Bild, inkl. Hintergrundpixeln."""
    im = Image.open(master / "01-swipe.png").convert("RGB")
    bg = gradient()
    band = (0, 0, SIZE[0], 240)
    diff = [(x, y) for y in range(band[1], band[3], 2) for x in range(band[0], band[2], 2)
            if sum(abs(a - b) for a, b in zip(im.getpixel((x, y)), bg.getpixel((x, y)))) > 30]
    xs, ys = [p[0] for p in diff], [p[1] for p in diff]
    box = (max(0, min(xs) - 6), max(0, min(ys) - 6), min(SIZE[0], max(xs) + 8), min(240, max(ys) + 8))
    return im.crop(box), (box[0], box[1])


def with_island(screen: Image.Image) -> Image.Image:
    screen = screen.copy()
    ImageDraw.Draw(screen).rounded_rectangle(ISLAND, radius=(ISLAND[3] - ISLAND[1]) // 2, fill=(0, 0, 0))
    return screen


def paste_rounded(canvas: Image.Image, src: Image.Image, box, radius: int, border: int = 0, shadow: bool = True) -> None:
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if abs(src.width / src.height - w / h) / (src.width / src.height) > 0.004:  # relativ: < 0,4 % (Rundung)
        fail(f"Verzerrung: Quelle {src.size} → Ziel {(w, h)}")
    if w > src.width or h > src.height:
        fail(f"Hochskalierung verboten: Quelle {src.size} → Ziel {(w, h)}")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    if shadow:
        layer = Image.new("L", SIZE, 0)
        layer.paste(mask, (x0, y0 + 14))
        layer = layer.filter(ImageFilter.GaussianBlur(21))
        dark = Image.new("RGB", SIZE, (15, 25, 35))
        canvas.paste(dark, (0, 0), layer.point(lambda v: round(v * 80 / 255)))
    if border:
        ImageDraw.Draw(canvas).rounded_rectangle((x0 - border, y0 - border, x1 + border, y1 + border),
                                                 radius=radius + border, fill=(32, 32, 35))
    canvas.paste(src.resize((w, h), Image.Resampling.LANCZOS), (x0, y0), mask)


def load_screen(path: Path) -> Image.Image:
    if not path.exists():
        fail(f"Rohscreen fehlt: {path}")
    im = Image.open(path)
    icc = im.info.get("icc_profile")
    if icc:
        im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"),
                                       outputMode="RGB")
    im = im.convert("RGB")
    if im.size != SCREEN:
        fail(f"{path.name}: {im.size} statt {SCREEN} (iPhone 17 Pro)")
    return im


# ---------- Ausschnitte sprachunabhängig finden (Karten, Textblöcke, Lücken) ----------

def _profiles(im: Image.Image):
    """Je Zeile: Anteil Kartengrau, Anzahl heller Pixel (Text/Fotos), Anzahl bunter Pixel (Fotos), Anzahl Orange."""
    small = im.resize((im.width // 3, im.height // 3), Image.Resampling.BOX)
    px = small.load(); w, h = small.size
    x0, x1 = 8, w - 8
    card, bright, colorful, orange = [], [], [], []
    for y in range(h):
        c = b = col = o = 0
        for x in range(x0, x1):
            r, g, bl = px[x, y]
            mx, mn = max(r, g, bl), min(r, g, bl)
            if 18 <= mn and mx <= 48 and mx - mn <= 10:
                c += 1
            if mx > 110:
                b += 1
            if mx - mn > 60 and mx > 90:
                col += 1
            if r > 200 and 70 < g < 150 and bl < 110:
                o += 1
        n = x1 - x0
        card.append(c / n); bright.append(b); colorful.append(col); orange.append(o / n)
    return card, bright, colorful, orange


def _segments(flags: list[bool], min_len: int = 2, bridge: int = 2) -> list[tuple[int, int]]:
    segs, start, gap = [], None, 0
    for y, f in enumerate(flags + [False] * (bridge + 1)):
        if f:
            if start is None:
                start = y
            gap = 0
        elif start is not None:
            gap += 1
            if gap > bridge:
                end = y - gap + 1
                if end - start >= min_len:
                    segs.append((start, end))
                start, gap = None, 0
    return segs


def _text_above(bright: list[int], top: int, reach: int = 45) -> int:
    """Oberkante eines Textblocks direkt über `top` (in 1/3-Auflösung); sonst `top`."""
    y = top - 1; seen = None
    while y > max(0, top - reach):
        if bright[y] > 2:
            seen = y
        elif seen is not None and all(bright[k] <= 2 for k in range(max(0, y - 4), y + 1)):
            break
        y -= 1
    return seen if seen is not None else top


def _photo_rows(colorful: list[int], top: int, bottom: int, run: int = 15) -> bool:
    """Echte Vorschaubilder: viele bunte Pixel über mindestens `run` Zeilen am Stück (bunter Text ist niedriger)."""
    streak = 0
    for y in range(top, bottom):
        streak = streak + 1 if colorful[y] > 25 else 0
        if streak >= run:
            return True
    return False


def _text_ink(p) -> bool:
    return max(p) > 90


def _orange_ink(p) -> bool:
    """Orange Titelschrift einschließlich geglätteter Kanten auf dunklem Grund."""
    return p[0] > 110 and p[0] - p[2] > 60 and p[0] - p[1] > 20


def _row_has(im: Image.Image, y: int, test, margin: int = 24) -> bool:
    px = im.load()
    return any(test(px[x, y]) for x in range(margin, im.width - margin))


def _row_uniform(im: Image.Image, y: int, margin: int = 24, tolerance: int = 16) -> bool:
    extrema = im.crop((margin, y, im.width - margin, y + 1)).getextrema()
    return max(hi for _, hi in extrema) - min(lo for lo, _ in extrema) <= tolerance


def _ink_top(im: Image.Image, start: int, test, reach: int, gap: int) -> int:
    """Oberste Tintenzeile über `start` (Vollauflösung): Akzente, Vokal-/Tonzeichen, Nastaliq-Oberlängen.

    Das 1/3-Profil glättet dünne Striche weg; ohne diesen Schritt schneidet der Ausschnitt sie ab."""
    top, miss, y = start, 0, start - 1
    while y >= max(0, start - reach) and miss < gap:
        if _row_has(im, y, test):
            top, miss = y, 0
        else:
            miss += 1
        y -= 1
    return top


def _margin_above(im: Image.Image, top: int, want: int, smooth: int = 3) -> int:
    """Bis zu `want` leere (einfarbige) Zeilen über `top` – nie in fremde Bedienelemente hinein.

    Die blasse Kantenglättung über der obersten Tintenzeile (bis `smooth` Zeilen) gehört zur Schrift; ohne diesen
    Schritt endete der Rand dort, und Titel klebten am Rahmen. Folgt darüber kein leerer Grund, ist es ein
    fremdes Element: dann bleibt es beim knappen Rand."""
    y, k = top, 0
    while k < smooth and y > 0 and not _row_uniform(im, y - 1):
        y, k = y - 1, k + 1
    if k and (y == 0 or not _row_uniform(im, y - 1)):
        y = top
    while y > max(0, top - want) and _row_uniform(im, y - 1):
        y -= 1
    return max(0, min(y, top - 2))


def _margin_below(im: Image.Image, bottom: int, want: int, back: int = 12) -> int:
    """Unterkante (exklusiv): bis zu `want` Zeilen unter `bottom`, aber vor der nächsten Textzeile.

    Reicht fremde Tinte bis an die Karte heran (Nastaliq-Oberlängen der Folgezeile), endet der Ausschnitt
    bis zu `back` Zeilen früher in der leeren Kartenunterkante."""
    y = bottom
    while y > bottom - back and _row_has(im, y - 1, _text_ink):
        y -= 1
    if y < bottom:
        return y
    while y < min(im.height, bottom + want) and not _row_has(im, y, _text_ink):
        y += 1
    return y


def _ink_span(im: Image.Image, y: int) -> str:
    px = im.load()
    xs = [x for x in range(24, im.width - 24) if _text_ink(px[x, y])]
    return f"Zeile {y}: Tinte x {xs[0]}..{xs[-1]} ({len(xs)} px)" if xs else f"Zeile {y}: leer"


def card_crop(im: Image.Image, want_photos: bool, start_y: int = 240) -> tuple[int, int, int, int]:
    """Erste Karte unterhalb von `start_y` (Vollauflösung) – mit Fotos, falls verlangt –, plus Text direkt darüber."""
    card, bright, colorful, _ = _profiles(im)
    segs = [s for s in _segments([c > 0.55 for c in card], min_len=12, bridge=8) if s[0] * 3 >= start_y]
    for top, bottom in segs:
        if want_photos and not _photo_rows(colorful, top, bottom):
            continue
        head = _text_above(bright, top)
        ink = _ink_top(im, head * 3, _text_ink, reach=90, gap=12) if head != top else head * 3
        crop = (24, _margin_above(im, ink, 18), SCREEN[0] - 24, _margin_below(im, bottom * 3 + 3, 9))
        if _row_has(im, crop[1], _text_ink):
            fail(f"Karten-Ausschnitt {crop} schneidet oben Text an – {_ink_span(im, crop[1])}")
        if _row_has(im, crop[3] - 1, _text_ink):
            fail(f"Karten-Ausschnitt {crop} schneidet unten Text an – {_ink_span(im, crop[3] - 1)}, "
                 f"Kartenende {bottom * 3}")
        return crop
    fail("Keine passende Karte im Screenshot gefunden")


def trash_header(im: Image.Image) -> tuple[int, int, int, int]:
    """Großer orangefarbener Titel „Papierkorb“ samt Zähler und Beschreibung – bis vor die nächste Karte."""
    card, bright, _, orange = _profiles(im)
    rows = [y for y in range(30, 300) if orange[y] > 0.04]
    if not rows:
        fail("Papierkorb-Titel nicht gefunden")
    top, title_end = rows[0], rows[-1]
    nxt = [s for s in _segments([c > 0.55 for c in card], min_len=12, bridge=8) if s[0] > title_end]
    limit = nxt[0][0] if nxt else min(len(bright), title_end + 120)
    text = [y for y in range(title_end, limit) if bright[y] > 2]
    last = text[-1] if text else title_end
    ink = _ink_top(im, top * 3, _orange_ink, reach=90, gap=24)
    end = min(SCREEN[1], last * 3 + 27)
    # Unterlängen der letzten Beschreibungszeile (Nastaliq, Indisch) nicht kappen – aber nie in die nächste Karte
    while end < min(SCREEN[1], limit * 3) and end < last * 3 + 60 and _row_has(im, end - 1, _text_ink):
        end += 1
    crop = (0, _margin_above(im, ink, 40), SCREEN[0], end)
    if _row_has(im, crop[1], _orange_ink):
        fail(f"Papierkorb-Kopf {crop}: Titel oben angeschnitten – {_ink_span(im, crop[1])}")
    return crop


def _row_extent(im: Image.Image, y0: int, y1: int) -> tuple[int, int] | None:
    """Waagerechte Ausdehnung heller Pixel (Text) in den Zeilen y0..y1 (1/3-Auflösung)."""
    small = im.resize((im.width // 3, im.height // 3), Image.Resampling.BOX)
    px = small.load(); xs = []
    for y in range(y0, y1):
        for x in range(8, small.width - 8):
            if max(px[x, y]) > 110:
                xs.append(x)
    return (min(xs), max(xs)) if xs else None


def trash_lens(im: Image.Image) -> tuple[int, int, int, int]:
    """Fußleiste des Papierkorbs: Entfernen-Knopf plus die zentrierte Zeile direkt darüber („Auswahl: 3 MB“).

    Der Hinweistext darüber läuft in der App unter der festen Fußleiste weiter (angeschnitten) und gehört
    deshalb nicht in die Lupe."""
    _, bright, colorful, orange = _profiles(im)
    rows = [y for y in range(400, len(orange)) if orange[y] > 0.5]
    if not rows:
        fail("Papierkorb: Entfernen-Knopf nicht gefunden")
    btn_top, btn_bottom = rows[0], rows[-1]
    width = im.width // 3
    top, y = btn_top, btn_top - 1
    while y > btn_top - 80:
        while y > btn_top - 80 and bright[y] <= 2:     # Lücke überspringen
            y -= 1
        end = y + 1; empty = 0
        while y > btn_top - 80 and empty < 3:
            empty = empty + 1 if bright[y] <= 2 else 0
            if colorful[y] > 25:
                break
            y -= 1
        start = y + empty + 1
        if start >= end:
            break
        extent = _row_extent(im, start, end)
        centred = extent is not None and abs((extent[0] + extent[1]) / 2 - width / 2) < 0.08 * width \
            and extent[1] - extent[0] < 0.6 * width
        if not centred:
            break
        top = start
    return (0, max(0, top * 3 - 24), SCREEN[0], min(SCREEN[1], btn_bottom * 3 + 20))


def remove_button(trash: Image.Image) -> tuple[int, int, int, int]:
    """Orangefarbener „… entfernen“-Knopf im unteren Bereich des echten Papierkorbs."""
    px = trash.load()
    pts = [(x, y) for y in range(1400, SCREEN[1] - 120, 3) for x in range(0, SCREEN[0], 3)
           if px[x, y][0] > 200 and 70 < px[x, y][1] < 150 and px[x, y][2] < 110]
    if len(pts) < 400:
        fail("Papierkorb: Entfernen-Knopf nicht gefunden")
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    m = 22
    return (max(0, min(xs) - m), max(0, min(ys) - m), min(SCREEN[0], max(xs) + m + 3), min(SCREEN[1], max(ys) + m + 3))


def uniform_sizes(slots: list[dict], language: str, rtl: bool) -> tuple[int, int]:
    """Eine Überschrift- und eine Untertitelgröße je Locale: die größte, die bei allen zehn Bildern passt."""
    hb = bands(language)[0]
    head_box = (66, hb[0], 1224, hb[1]) if rtl else (EDGE, hb[0], 1254, hb[1])
    minimum = 50
    head = min(place_text(None, s["headline_lines"], language, "head", head_box, 110, minimum, rtl)["size"] for s in slots)
    sub = min(subtitle(None, s["subtitle"], language, rtl)["size"] for s in slots)
    return head, sub


def text_band(canvas: Image.Image, slot: dict, language: str, rtl: bool, logo, sizes: tuple[int, int]) -> dict:
    image, (lx, ly) = logo
    x = SIZE[0] - lx - image.width if rtl else lx
    canvas.paste(image, (x, ly))
    hb = bands(language)[0]
    head_box = (66, hb[0], 1224, hb[1]) if rtl else (EDGE, hb[0], 1254, hb[1])
    for part in slot["headline_lines"] + [slot["subtitle"]]:
        if FORBIDDEN.search(part):
            fail(f"Verbotenes Wort ({language}): {part}")
    head = place_text(canvas, slot["headline_lines"], language, "head", head_box, sizes[0], 50, rtl)
    sub = subtitle(canvas, slot["subtitle"], language, rtl, sizes[1])
    return {"headline": head, "subtitle": sub}


def save(canvas: Image.Image, target: Path) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(target, format="PNG", optimize=True, icc_profile=SRGB_ICC)
    with Image.open(target) as im:
        if im.size != SIZE or im.mode != "RGB" or "A" in im.getbands():
            fail(f"{target}: Format {im.size} {im.mode}")
    return hashlib.sha256(target.read_bytes()).hexdigest()


def render_locale(locale: str, spec: dict, raw: Path, master: Path, out: Path, logo) -> list[dict]:
    language, slots = spec["language"], spec["slots"]
    rtl = bool(spec.get("rtl")) or language in RTL
    sizes = uniform_sizes(slots, language, rtl) if locale not in ENGLISH_MASTER else (0, 0)
    rows = []
    for index, slot in enumerate(slots, 1):
        target = out / locale / slot["file"]
        if locale in ENGLISH_MASTER:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(master / slot["file"], target)
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            rows.append({"file": slot["file"], "source": "r5-master", "native_sha256": digest, "sha256": digest})
            continue
        if language == "en":  # en-AU: freigegebenes r5-Bild, nur das Textband neu gesetzt
            canvas = Image.open(master / slot["file"]).convert("RGB")
            canvas.paste(gradient().crop((0, 0, SIZE[0], TEXT_BAND)), (0, 0))
            layout = text_band(canvas, slot, language, rtl, logo, sizes)
            rows.append({"file": slot["file"], "source": "r5-master+text", "layout": layout,
                         "native_sha256": hashlib.sha256((master / slot["file"]).read_bytes()).hexdigest(),
                         "sha256": save(canvas, target)})
            continue
        folder = screens_dir(raw, language)
        canvas = gradient()
        layout = text_band(canvas, slot, language, rtl, logo, sizes)
        screen = with_island(load_screen(folder / RAW[index]))
        paste_rounded(canvas, screen, PHONE_BOX, PHONE_RADIUS, border=8)
        details = []
        if index == 2:
            y = 1110
            for name, photos in ((RAW[2], True), (DUPLICATES, True)):
                shot = load_screen(folder / name)
                crop = card_crop(shot, want_photos=photos)
                w = 1080; h = round((crop[3] - crop[1]) * w / (crop[2] - crop[0]))
                box = (120, y, 120 + w, y + h)
                if box[3] > PHONE_BOX[3] - 30:
                    fail(f"Bild 2 ({language}): Ausschnitte zu hoch ({box[3]})")
                paste_rounded(canvas, shot.crop(crop), box, 26, border=5)
                details.append({"source": name, "crop": crop, "box": box})
                y = box[3] + 10  # Karten liegen wie in r5 direkt aneinander (Rahmen trennt)
        if index == 3:
            trash = load_screen(folder / RAW[3])
            crop = trash_header(trash)
            w = 1080; h = round((crop[3] - crop[1]) * w / (crop[2] - crop[0]))
            # Mittig über dem eigenen Bereich im iPhone: die größere Lupe verdeckt das Original vollständig.
            scale = (PHONE_BOX[2] - PHONE_BOX[0]) / SCREEN[0]
            top = round(PHONE_BOX[1] + (crop[1] + crop[3]) / 2 * scale - h / 2)
            box = (120, max(PHONE_BOX[1] + 160, top), 120 + w, max(PHONE_BOX[1] + 160, top) + h)
            paste_rounded(canvas, trash.crop(crop), box, 26, border=5)
            details.append({"source": RAW[3], "crop": crop, "box": box})
            button = trash_lens(trash)
            bw, bh = button[2] - button[0], button[3] - button[1]
            # Lupe direkt über dem echten Knopf (keine zweite Kopie an anderer Stelle): gleiche Mitte wie im iPhone.
            scale = (PHONE_BOX[2] - PHONE_BOX[0]) / SCREEN[0]
            cx = PHONE_BOX[0] + (button[0] + button[2]) / 2 * scale
            cy = PHONE_BOX[1] + (button[1] + button[3]) / 2 * scale
            w = min(bw, 1080); h = round(bh * w / bw)
            bx = max(120, min(SIZE[0] - 120 - w, round(cx - w / 2)))
            by = min(PHONE_BOX[3] - h - 40, round(cy - h / 2))
            bbox = (bx, by, bx + w, by + h)
            paste_rounded(canvas, trash.crop(button), bbox, 30, border=5)
            details.append({"source": RAW[3], "crop": button, "box": bbox})
        native = {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
                  for name in [RAW[index]] + [d["source"] for d in details]}
        rows.append({"file": slot["file"], "source": RAW[index], "native_sha256": native[RAW[index]],
                     "native_sources": native, "details": details, "layout": layout, "sha256": save(canvas, target)})
    return rows


def screens_dir(raw: Path, language: str) -> Path:
    """Rohscreens liegen in <raw>/<sprache>/screenshots (Aufnahme-Ausgabe) oder direkt in <raw>/<sprache>."""
    nested = raw / language / "screenshots"
    return nested if nested.is_dir() else raw / language


def captured(raw: Path, language: str) -> bool:
    folder = screens_dir(raw, language)
    return all((folder / name).exists() for name in list(RAW.values()) + [DUPLICATES])


def contact_sheets(out: Path, locales: list[str], sheet_dir: Path, per_sheet: int = 10) -> list[Path]:
    sheet_dir.mkdir(parents=True, exist_ok=True)
    w = 150; h = round(w * SIZE[1] / SIZE[0]); gap = 8; label = 34
    paths = []
    for start in range(0, len(locales), per_sheet):
        chunk = locales[start:start + per_sheet]
        sheet = Image.new("RGB", (gap + 10 * (w + gap), len(chunk) * (h + label + gap) + gap), (250, 250, 250))
        d = ImageDraw.Draw(sheet)
        for row, loc in enumerate(chunk):
            y = gap + row * (h + label + gap)
            d.text((gap, y), loc, fill=(0, 0, 0), font=face(font_file("Noto Sans", "Bold"), 24))
            for col, file in enumerate(sorted(p.name for p in (out / loc).glob("[01]*.png"))):
                with Image.open(out / loc / file) as im:
                    sheet.paste(im.resize((w, h), Image.Resampling.LANCZOS), (gap + col * (w + gap), y + label))
        path = sheet_dir / f"contact-{start // per_sheet + 1:02}.jpg"
        sheet.save(path, quality=82)
        paths.append(path)
    return paths


def qa_previews(out: Path, locales: list[str], dest: Path, raw: Path | None = None, copy: dict | None = None) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for loc in locales:
        if raw is not None and copy is not None and copy[loc]["language"] != "en":
            folder = screens_dir(raw, copy[loc]["language"])
            for name in (RAW[2], DUPLICATES, RAW[3]):
                if (folder / name).exists():
                    with Image.open(folder / name) as im:
                        im.convert("RGB").resize((603, 1311), Image.Resampling.LANCZOS).save(
                            dest / f"raw-{loc}-{Path(name).stem}.jpg", quality=84)
        for png in sorted((out / loc).glob("[01]*.png")):
            with Image.open(png) as im:
                im.convert("RGB").resize((660, 1434), Image.Resampling.LANCZOS).save(dest / f"{loc}-{png.stem}.jpg", quality=84)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--copy", type=Path, default=ROOT / "app-store/concepts/A/locales/r5-copy-50.json")
    parser.add_argument("--master", type=Path, default=ROOT / "app-store/concepts/A/r5/en-US")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--locales", default="all", help="all, auto oder Kommaliste von Store-Locales")
    parser.add_argument("--sheets", type=Path)
    parser.add_argument("--qa", default="", help="Kommaliste von Locales, deren Bilder halbaufgelöst in <sheets>/qa landen")
    args = parser.parse_args()
    if not features.check("raqm"):
        fail("Pillow ohne RAQM – Textformung für Arabisch/Indisch fehlt")
    copy = json.loads(args.copy.read_text(encoding="utf-8"))["locales"]
    if args.locales == "auto":  # alles, wofür vollständige Aufnahmen vorliegen, plus die englischen Locales
        wanted = sorted(l for l, v in copy.items() if v["language"] == "en" or captured(args.raw, v["language"]))
        skipped = sorted(l for l in copy if l not in wanted)
        print("Ohne vollständige Aufnahmen (übersprungen):", ", ".join(skipped) or "keine")
    else:
        wanted = sorted(copy) if args.locales == "all" else [l.strip() for l in args.locales.split(",") if l.strip()]
    missing_raw = sorted({copy[l]["language"] for l in wanted if l not in ENGLISH_MASTER and copy[l]["language"] != "en"
                          and not captured(args.raw, copy[l]["language"])})
    if missing_raw:
        fail("Keine Aufnahmen für: " + ", ".join(missing_raw))
    logo = logo_from_master(args.master)
    report = {}
    for locale in wanted:
        report[locale] = render_locale(locale, copy[locale], args.raw, args.master, args.out, logo)
        print(f"PASS {locale}: {len(report[locale])} Bilder", flush=True)
    (args.out / "render-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.sheets:
        for path in contact_sheets(args.out, wanted, args.sheets):
            print("Kontaktbogen", path)
        qa = [l.strip() for l in args.qa.split(",") if l.strip() in wanted]
        if qa:
            qa_previews(args.out, qa, args.sheets / "qa", args.raw, copy)
    print(f"RENDER_PASS {len(wanted)} Locales, {sum(len(v) for v in report.values())} Bilder")
    return 0


if __name__ == "__main__":
    sys.exit(main())
