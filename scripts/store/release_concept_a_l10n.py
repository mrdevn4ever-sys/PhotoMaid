#!/usr/bin/env python3
"""GaleriQ 1.0.2 – Konzept-A-Bilder (50 Store-Locales × 10) für die Lane `store_screenshots` bereitstellen.

  stage     Im Workflow, mit den Rohaufnahmen: kopiert die gerenderten Bilder nach
            app-store/screenshots/<locale>/01.png … 10.png, schreibt Index und Kontaktbogen und
            prüft jede Datei unabhängig vom Renderer (PNG/ICC/Größe, Bindung an die echte
            App-Aufnahme bzw. den freigegebenen englischen Master, Textband, Bildtexte).
            Ergebnis: docs/review/RELEASE_1_0_2_NATIVE_AUDIT.json – Sichtprüfung NOT RUN.
  finalize  Erst nach der echten Sichtprüfung: bindet die Befunde je Datei an SHA-256 und schreibt
            RELEASE_1_0_2_VISUAL_REVIEW.json und RELEASE_1_0_2_FILE_AUDIT.json (Vertrag von
            fastlane/store_screenshots.rb). Ein einziger Befund ≠ PASS hält alles an.

Kein Kontakt zu Apple, keine Zugangsdaten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageStat

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from metadata_texts import APPLE_LOCALES  # noqa: E402

COPY = ROOT / "app-store/concepts/A/locales/r5-copy-50.json"
MASTER_COPY = ROOT / "app-store/concepts/A/r5-copy-en.json"
MASTER_DIR = ROOT / "app-store/concepts/A/r5/en-US"
TARGET = ROOT / "app-store/screenshots"
REVIEW = ROOT / "docs/review"
INDEX = REVIEW / "RELEASE_1_0_2_INDEX.json"
CONTACT = REVIEW / "RELEASE_1_0_2_CONTACT_SHEET.jpg"
NATIVE = REVIEW / "RELEASE_1_0_2_NATIVE_AUDIT.json"
VISUAL = REVIEW / "RELEASE_1_0_2_VISUAL_REVIEW.json"
AUDIT = REVIEW / "RELEASE_1_0_2_FILE_AUDIT.json"

# Feste Bindungen (identisch mit fastlane/store_screenshots.rb)
MASTER_SHA256 = "ab8f9d85dadfeeabd1a301f1c67aed5355644a86592eb94177911c96652a3ecf"
COPY_SHA256 = "9b7e42d973d9101413ae2e6765622e139a4142a517e0d23d9d60ce5a8aaa3a44"
AUDIT_MARKER = ("LOCALIZED_TECHNICAL_PASS 50 Store locales, 45 UI languages, "
                "500 PNG native-pixel/ICC/hash-bound checks; VISUAL_NOT_RUN")
VISUAL_METHOD = "actual final pixels reviewed full-size and search-size"
VISUAL_KEYS = ("status", "full_size", "search_size", "native_ui_language", "not_clipped", "policy_copy",
               "rtl_if_applicable")

# Geometrie der Konzept-A-Bilder – hier bewusst unabhängig vom Renderer festgehalten
SIZE = (1320, 2868)
SCREEN = (1206, 2622)
PHONE = (180, 700, 1140, 2787)
TEXT_BAND = 690
COMPARE_ROWS = (165, 240)   # Bildschirmzeilen unter der Dynamic Island, von keiner Lupe/Karte überdeckt
MAX_MEAN_DIFF = 6.0
ENGLISH_MASTER = {"en-US", "en-GB", "en-CA"}
NATIVE_SOURCE = {1: "concept-a-swipe.png", 2: "concept-a-large-files.png", 3: "concept-a-trash.png",
                 4: "vault-media.png", 5: "concept-a-later.png", 6: "concept-a-months.png",
                 7: "concept-a-similar.png", 8: "concept-a-collage.png", 9: "concept-a-editor.png",
                 10: "concept-a-games.png"}
POLICY = re.compile(r"\bfree\b|freely|gratis|grátis|gratuit|kostenlos|photomaid|arrumo|"
                    r"\d\s?[€$£¥₹]|[€$£¥₹]\s?\d", re.I)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit(f"FAIL: {message}")


def dump(path: Path, data: dict) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return sha(path)


def png_header(path: Path) -> list[str]:
    """Eigene PNG-Prüfung wie die Lane: 8-bit RGB ohne Interlace/tRNS, 1320×2868, vollständig."""
    problems = []
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return ["kein PNG"]
    width, height, depth, color, comp, filt, inter = struct.unpack(">IIBBBBB", data[16:29])
    if zlib.crc32(data[12:29]) != struct.unpack(">I", data[29:33])[0]:
        problems.append("IHDR-CRC")
    if (depth, color, comp, filt, inter) != (8, 2, 0, 0, 0):
        problems.append(f"kein 8-bit RGB ({depth},{color},{inter})")
    if (width, height) != SIZE:
        problems.append(f"Größe {width}×{height}")
    pos, chunks = 8, []
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        chunks.append(kind)
        pos += 12 + length
        if kind == b"IEND":
            break
    if b"tRNS" in chunks:
        problems.append("Alpha (tRNS)")
    if b"IEND" not in chunks:
        problems.append("IEND fehlt")
    if b"iCCP" not in chunks:
        problems.append("ICC-Profil fehlt")
    return problems


def icc_is_srgb(im: Image.Image) -> bool:
    raw = im.info.get("icc_profile")
    if not raw:
        return False
    import io
    profile = ImageCms.ImageCmsProfile(io.BytesIO(raw))
    return "srgb" in ImageCms.getProfileDescription(profile).lower().replace(" ", "")


def screen_region(screen: Image.Image) -> Image.Image:
    """Gleiche Bildschirmzeilen wie im fertigen Bild, auf Telefonbreite verkleinert."""
    w, h = PHONE[2] - PHONE[0], PHONE[3] - PHONE[1]
    small = screen.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    y0, y1 = (round(r * h / SCREEN[1]) for r in COMPARE_ROWS)
    return small.crop((60, y0, w - 60, y1))


def final_region(final: Image.Image) -> Image.Image:
    w, h = PHONE[2] - PHONE[0], PHONE[3] - PHONE[1]
    y0, y1 = (round(r * h / SCREEN[1]) for r in COMPARE_ROWS)
    return final.crop((PHONE[0] + 60, PHONE[1] + y0, PHONE[2] - 60, PHONE[1] + y1))


def mean_diff(a: Image.Image, b: Image.Image) -> float:
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3


def text_band_ink(final: Image.Image) -> int:
    """Dunkle Schriftpixel im hellen Textband (Überschrift + Untertitel) – leer heißt: Text fehlt."""
    band = final.crop((0, 240, SIZE[0], TEXT_BAND)).convert("L").resize((SIZE[0] // 4, (TEXT_BAND - 240) // 4))
    return sum(band.histogram()[:90])


def raw_folder(raw: Path, language: str) -> Path:
    nested = raw / language / "screenshots"
    return nested if nested.is_dir() else raw / language


def git_head() -> str:
    env = os.environ.get("GITHUB_SHA", "")
    if re.fullmatch(r"[0-9a-f]{40}", env):
        return env
    return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()


def contact_sheet(locales: list[str]) -> None:
    """Alle 50 Locales auf einem Bogen: zwei Spalten à 25 Zeilen, je Zeile die zehn Bilder."""
    w, h, gap, label = 84, 183, 6, 120
    col_w = label + 10 * (w + gap)
    rows = 25
    sheet = Image.new("RGB", (2 * col_w + 3 * gap, rows * (h + gap) + gap), (245, 245, 247))
    draw = ImageDraw.Draw(sheet)
    for i, loc in enumerate(locales):
        x = gap + (i // rows) * (col_w + gap)
        y = gap + (i % rows) * (h + gap)
        draw.text((x + 4, y + h // 2 - 8), loc, fill=(0, 0, 0))
        for n in range(1, 11):
            with Image.open(TARGET / loc / f"{n:02}.png") as im:
                sheet.paste(im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS), (x + label + (n - 1) * (w + gap), y))
    CONTACT.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(CONTACT, quality=85)


def stage(args: argparse.Namespace) -> int:
    require(sha(COPY) == COPY_SHA256, "Bildtexte r5-copy-50.json weichen von der Freigabe ab")
    require(sha(MASTER_COPY) == MASTER_SHA256, "Englischer r5-Text weicht von der Freigabe ab")
    copy = json.loads(COPY.read_text(encoding="utf-8"))["locales"]
    locales = sorted(APPLE_LOCALES)
    require(len(locales) == 50 and sorted(copy) == locales, "Store-Locales (Metadaten) ≠ Bildtexte")
    report = json.loads((args.out / "render-report.json").read_text(encoding="utf-8"))
    require(sorted(report) == locales, f"Render-Bericht unvollständig: {len(report)}/50 Locales")
    languages = sorted({copy[l]["language"] for l in locales})
    require(len(languages) == 45, f"{len(languages)} statt 45 UI-Sprachen")

    if TARGET.exists():
        shutil.rmtree(TARGET)
    index_rows, checks, failures, seen = [], [], [], {}
    for loc in locales:
        spec, rows = copy[loc], report[loc]
        language = spec["language"]
        require([r["file"] for r in rows] == [s["file"] for s in spec["slots"]] and len(rows) == 10,
                f"{loc}: Reihenfolge/Anzahl der Bilder")
        files = []
        for n, (row, slot) in enumerate(zip(rows, spec["slots"]), 1):
            src = args.out / loc / row["file"]
            require(src.is_file() and sha(src) == row["sha256"], f"{loc}/{row['file']}: Datei/SHA ≠ Render-Bericht")
            dest = TARGET / loc / f"{n:02}.png"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            digest = sha(dest)
            problems = png_header(dest)
            with Image.open(dest) as im:
                im.load()
                if im.mode != "RGB" or im.size != SIZE:
                    problems.append(f"Modus/Größe {im.mode} {im.size}")
                if not icc_is_srgb(im):
                    problems.append("kein sRGB-Profil")
                final = im.convert("RGB")
            text = " ".join(slot["headline_lines"] + [slot["subtitle"]])
            if POLICY.search(text):
                problems.append(f"Bildtext verletzt Regeln: {POLICY.search(text).group(0)}")
            ink = None
            if loc in ENGLISH_MASTER:
                master = MASTER_DIR / row["file"]
                native, diff = sha(master), 0.0
                if native != digest:
                    problems.append("englischer Master nicht 1:1")
                source = f"r5/en-US/{row['file']}"
            elif language == "en":
                master = MASTER_DIR / row["file"]
                native, source = sha(master), f"r5/en-US/{row['file']}"
                with Image.open(master) as m:
                    lower = (0, TEXT_BAND, SIZE[0], SIZE[1])
                    diff = mean_diff(final.crop(lower), m.convert("RGB").crop(lower))
                if diff != 0.0:
                    problems.append(f"en-AU: Bild unterhalb des Textbands ≠ Master ({diff:.3f})")
                ink = text_band_ink(final)
            else:
                path = raw_folder(args.raw, language) / NATIVE_SOURCE[n]
                if not path.is_file():
                    problems.append(f"Rohaufnahme fehlt: {language}/{NATIVE_SOURCE[n]}")
                    native, diff = "0" * 64, 999.0
                else:
                    native = sha(path)
                    if native != row.get("native_sha256"):
                        problems.append("Rohaufnahme ≠ Render-Bericht")
                    with Image.open(path) as raw_im:
                        if raw_im.size != SCREEN:
                            problems.append(f"Rohaufnahme {raw_im.size} statt {SCREEN}")
                        diff = mean_diff(final_region(final), screen_region(raw_im))
                    if diff > MAX_MEAN_DIFF:
                        problems.append(f"iPhone-Bild passt nicht zur App-Aufnahme (Abweichung {diff:.2f})")
                source = f"{language}/{NATIVE_SOURCE[n]}"
                ink = text_band_ink(final)
                if digest in seen:
                    problems.append(f"identisch mit {seen[digest]}")
                seen[digest] = f"{loc}/{n:02}.png"
            if ink is not None and ink < 400:
                problems.append(f"Textband fast leer ({ink})")
            status = "PASS" if not problems else "FAIL"
            if problems:
                failures.append(f"{loc}/{n:02}.png: " + "; ".join(problems))
            files.append({"file": f"{n:02}.png", "slot": row["file"], "sha256": digest,
                          "size_bytes": dest.stat().st_size, "native_source": source,
                          "native_source_sha256": native})
            checks.append({"locale": loc, "file": f"{n:02}.png", "status": status, "screen_mean_diff": round(diff, 3),
                           "text_band_ink": ink, "problems": problems})
        index_rows.append({"locale": loc, "language": language, "rtl": bool(spec.get("rtl")), "files": files})
        print(f"{'PASS' if all(c['status'] == 'PASS' for c in checks if c['locale'] == loc) else 'FAIL'} {loc}", flush=True)

    contact_sheet(locales)
    index = {"schema": 1, "status": "STAGED_VISUAL_NOT_RUN", "master_sha256": MASTER_SHA256,
             "copy_bundle_sha256": COPY_SHA256, "store_locale_count": 50, "ui_language_count": len(languages),
             "png_count": 500, "capture_run": args.capture_run, "render_run": args.render_run,
             "commit": git_head(), "contact_sheet_sha256": sha(CONTACT), "locales": index_rows}
    index_sha = dump(INDEX, index)
    me = Path(__file__).resolve()
    native = {"schema": 1, "status": "PASS" if not failures else "FAIL",
              "auditor_result": AUDIT_MARKER if not failures else f"FAIL {len(failures)} of 500",
              "auditor": str(me.relative_to(ROOT)), "auditor_commit": git_head(), "auditor_sha256": sha(me),
              "source_index_sha256": index_sha, "store_locale_count": 50, "ui_language_count": len(languages),
              "png_count": 500, "visual_qa": "NOT RUN",
              "method": ("PNG-Header/ICC/Größe je Datei; Telefonbild gegen die echte App-Aufnahme "
                         f"(Bildschirmzeilen {COMPARE_ROWS[0]}–{COMPARE_ROWS[1]}, mittlere Abweichung ≤ {MAX_MEAN_DIFF}); "
                         "englische Master byte-gleich, en-AU unterhalb des Textbands pixelgleich; Textband nicht leer; "
                         "Bildtexte ohne Preis-/Gratiswörter und ohne alten Namen; keine Doppelungen."),
              "failures": failures, "checks": checks}
    dump(NATIVE, native)
    for path in (AUDIT, VISUAL):       # ältere Abnahmen gelten für neue Pixel nie
        if path.exists():
            path.unlink()
    print(f"{'NATIVE_AUDIT_PASS' if not failures else 'NATIVE_AUDIT_FAIL'} 50 Locales, 500 PNG, Index {index_sha}")
    for line in failures[:60]:
        print("  " + line)
    return 0 if not failures else 1


def finalize(args: argparse.Namespace) -> int:
    """Befunde der Sichtprüfung (JSON: locales → {status, notes, files?}) an die finalen Pixel binden."""
    index_sha = sha(INDEX)
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    native = json.loads(NATIVE.read_text(encoding="utf-8"))
    require(native["status"] == "PASS" and native["auditor_result"] == AUDIT_MARKER, "Pixel-Audit nicht PASS")
    require(native["source_index_sha256"] == index_sha, "Pixel-Audit gehört zu einem anderen Index")
    require(index["contact_sheet_sha256"] == sha(CONTACT), "Kontaktbogen geändert")
    decisions = json.loads(args.review.read_text(encoding="utf-8"))
    require(sorted(decisions["locales"]) == sorted(r["locale"] for r in index["locales"]), "Sichtprüfung: Locales fehlen")
    visual_rows, audit_rows, open_items = [], [], []
    checks = {(c["locale"], c["file"]): c["status"] for c in native["checks"]}
    for row in index["locales"]:
        loc, decision = row["locale"], decisions["locales"][row["locale"]]
        files_v, files_a = [], []
        for f in row["files"]:
            path = TARGET / loc / f["file"]
            require(sha(path) == f["sha256"], f"{loc}/{f['file']}: Pixel seit dem Audit geändert")
            per_file = decision.get("files", {}).get(f["file"], {})
            verdict = {k: per_file.get(k, decision["status"]) for k in VISUAL_KEYS}
            if verdict["status"] != "PASS" or any(v != "PASS" for v in verdict.values()):
                open_items.append(f"{loc}/{f['file']}: {per_file.get('note') or decision.get('notes', '')}")
            files_v.append({"file": f["file"], "sha256": f["sha256"], **verdict})
            ok = verdict["status"] == "PASS" and all(v == "PASS" for v in verdict.values())
            files_a.append({"file": f["file"], "sha256": f["sha256"], "size_bytes": path.stat().st_size,
                            "pixels": list(SIZE), "mode": "RGB", "render_integrity": "PASS",
                            "independent_audit": checks[(loc, f["file"])], "visual": "PASS" if ok else "FAIL",
                            "native_source": f["native_source"], "native_source_sha256": f["native_source_sha256"]})
        status = "PASS" if all(x["visual"] == "PASS" and x["independent_audit"] == "PASS" for x in files_a) else "FAIL"
        visual_rows.append({"locale": loc, "status": status, "notes": decision.get("notes", ""), "files": files_v})
        audit_rows.append({"locale": loc, "status": status, "files": files_a})
    passed = not open_items
    visual = {"schema": 1, "status": "PASS" if passed else "FAIL", "method": VISUAL_METHOD,
              "details": decisions.get("method_details", ""), "reviewer": decisions.get("reviewer", ""),
              "source_index_sha256": index_sha, "contact_sheet_sha256": index["contact_sheet_sha256"],
              "locales": visual_rows}
    visual_sha = dump(VISUAL, visual)
    audit = {"schema": 2, "status": "PASS" if passed else "FAIL", "independent_native_pixel_audit": native["status"],
             "final_visual_qa": "PASS" if passed else "FAIL", "locale_count": 50, "file_count": 500,
             "source_index_sha256": index_sha, "master_sha256": MASTER_SHA256, "copy_bundle_sha256": COPY_SHA256,
             "contact_sheet_sha256": index["contact_sheet_sha256"], "native_audit_evidence_sha256": sha(NATIVE),
             "visual_review_evidence_sha256": visual_sha, "capture_run": index["capture_run"],
             "render_run": index["render_run"], "locales": audit_rows}
    dump(AUDIT, audit)
    print(("FILE_AUDIT_PASS" if passed else "FILE_AUDIT_FAIL") + f" 50 Locales, 500 PNG; offen: {len(open_items)}")
    for line in open_items[:60]:
        print("  " + line)
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("stage")
    s.add_argument("--out", type=Path, required=True, help="Ausgabe von render_concept_a_l10n.py")
    s.add_argument("--raw", type=Path, required=True, help="Rohaufnahmen <sprache>/screenshots/*.png")
    s.add_argument("--capture-run", required=True)
    s.add_argument("--render-run", required=True)
    f = sub.add_parser("finalize")
    f.add_argument("--review", type=Path, required=True)
    args = parser.parse_args()
    return stage(args) if args.command == "stage" else finalize(args)


if __name__ == "__main__":
    sys.exit(main())
