#!/usr/bin/env python
"""Fail-closed QA of all 50 r5 Concept A marketing-copy translations.

Run with the project-local HarfBuzz/FreeType venv before native screenshot
rendering. This does NOT certify localized app UI, system dialogs, or pixels.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import unicodedata

from locale_text_hb import layout_text

ROOT = Path(__file__).resolve().parents[2]
COPY = ROOT / "app-store/concepts/A/locales/r5-copy-50.json"
MASTER = ROOT / "app-store/concepts/A/r5-copy-en.json"
APPLE = ROOT / "scripts/store/metadata_texts.py"
FONT_MANIFEST = ROOT / "app-store/concepts/A/fonts/manifest.json"
FORBIDDEN = re.compile(
    r"free|gr[aá]tis|kostenlos|kostenfrei|\bfrei\b|gratuit|\blibre\b|\blivre\b|photomaid",
    re.IGNORECASE,
)
RIGHT_TO_LEFT = {"ar-SA", "he", "ur-PK"}


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _app_language(locale: str) -> str:
    return {"no": "nb", "sl-SI": "sl", "pt-BR": "pt-BR", "pt-PT": "pt-PT",
            "zh-Hans": "zh-Hans", "zh-Hant": "zh-Hant"}.get(locale, locale.split("-")[0])


def audit(copy_path: Path = COPY) -> dict:
    data = json.loads(copy_path.read_text(encoding="utf-8"))
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    expected = runpy.run_path(str(APPLE))["APPLE_LOCALES"]
    assert len(expected) == len(set(expected)) == 50
    assert data["schema"] == 1 and data["source_master"] == MASTER.name
    assert list(data["locales"]) == list(expected), "Store locale set/order changed"
    assert len({_app_language(loc) for loc in expected}) == 45
    names = [slot["file"] for slot in master["slots"]]
    assert len(names) == len(set(names)) == 10
    font_meta = json.loads(FONT_MANIFEST.read_text(encoding="utf-8"))
    for key in ("font", "license"):
        p = FONT_MANIFEST.parent / font_meta[key]["path"]
        assert p.is_file() and _hash(p) == font_meta[key]["sha256"], p
    report = {"status": "PASS", "copy_sha256": _hash(copy_path),
              "master_sha256": _hash(MASTER), "font_manifest_sha256": _hash(FONT_MANIFEST),
              "locales": {}, "language_count": 45, "store_locale_count": 50, "slot_count": 500}
    for locale in expected:
        item = data["locales"][locale]
        assert item["rtl"] is (locale in RIGHT_TO_LEFT), locale
        assert item["language"] == _app_language(locale), locale
        assert len(item["slots"]) == 10, locale
        assert [row["file"] for row in item["slots"]] == names, locale
        rows = []
        for index, slot in enumerate(item["slots"]):
            assert set(slot) == {"file", "headline_lines", "subtitle"}, (locale, index)
            lines = slot["headline_lines"]
            assert isinstance(lines, list) and 1 <= len(lines) <= 2 and all(
                isinstance(v, str) and v and v.strip() == v for v in lines), (locale, index)
            subtitle = slot["subtitle"]
            assert isinstance(subtitle, str) and subtitle and subtitle.strip() == subtitle
            visible = " ".join(lines) + " " + subtitle
            assert not FORBIDDEN.search(visible), (locale, index, "forbidden term")
            assert not any(unicodedata.category(ch) == "Sc" for ch in visible), (
                locale, index, "currency symbol")
            assert "\ufffd" not in visible and "\u25a1" not in visible, (locale, index, "replacement glyph")
            h = layout_text(" ".join(lines), locale, (96, 255, 1224, 495), 110, 42,
                            role="headline", forced_lines=lines).receipt()
            s = layout_text(subtitle, locale, (96, 528, 1224, 655), 57, 35,
                            role="subtitle", max_lines=2).receipt()
            optical = 1224 if item["rtl"] else 96
            assert h["optical_edge"] == s["optical_edge"] == optical
            assert h["direction"] == s["direction"] == ("rtl" if item["rtl"] else "ltr")
            assert h["lines"] == lines and len(s["lines"]) <= 2
            if locale == "en-US":
                assert lines == master["slots"][index]["headline_lines"]
                assert subtitle == master["slots"][index]["subtitle"]
            rows.append({"file": slot["file"], "headline": h, "subtitle": s})
        assert "GaleriQ Pro" in " ".join(item["slots"][9]["headline_lines"]) + " " + item["slots"][9]["subtitle"], locale
        report["locales"][locale] = {"app_language": item["language"], "rtl": item["rtl"], "rows": rows}
    assert sum(len(value["rows"]) for value in report["locales"].values()) == 500
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copy", type=Path, default=COPY)
    parser.add_argument("--output", type=Path, help="Save complete text and font layout evidence as UTF-8 JSON")
    args = parser.parse_args()
    result = audit(args.copy)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        assert json.loads(args.output.read_text(encoding="utf-8"))["slot_count"] == 500
    print("COPY_LAYOUT_PASS", result["store_locale_count"], "Store locales,",
          result["language_count"], "app languages,", result["slot_count"], "slots,",
          "RTL", ",".join(sorted(RIGHT_TO_LEFT)))
