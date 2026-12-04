#!/usr/bin/env python3
"""Read-only installed-runtime resource inventory, not a PhotoKit dialog test."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess

TITLE_KEY = "DELETE_WARNING_TITLE_CLIENT_PHOTOS"
BUNDLE = "System/Library/PrivateFrameworks/PhotoLibraryServices.framework"


def inspect(runtime: str, installed: dict) -> dict:
    matches = [row for row in installed["runtimes"]
               if row.get("identifier") == runtime and row.get("isAvailable")]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one available runtime {runtime}; got {len(matches)}")
    selected = matches[0]
    root = Path(selected["bundlePath"]) / "Contents/Resources/RuntimeRoot"
    bundle = root / BUNDLE
    if not bundle.is_dir():
        raise FileNotFoundError(f"Installed simulator bundle absent: {bundle}")
    result = {"runtime": runtime, "version": selected.get("version"),
              "buildversion": selected.get("buildversion"), "bundle": BUNDLE,
              "scope": "Resource inventory only; no system dialog or GaleriQ app was opened",
              "locales": {}}
    for locale in ("en", "de", "ar", "ja"):
        folder = bundle / f"{locale}.lproj"
        files = sorted(p for p in folder.rglob("*") if p.is_file()
                       and p.suffix in (".strings", ".stringsdict", ".loctable")) if folder.is_dir() else []
        title_file = folder / "PhotoLibraryServices.stringsdict"
        title = None
        if title_file.is_file():
            strings = plistlib.loads(title_file.read_bytes())
            title = strings.get(TITLE_KEY)
        result["locales"][locale] = {
            "lproj_exists": folder.is_dir(), "resource_file_count": len(files),
            "resource_file_names": [p.name for p in files],
            "title_key_present": title is not None,
            "title_key_value": title,
            "title_resource_sha256": hashlib.sha256(title_file.read_bytes()).hexdigest()
            if title_file.is_file() else None,
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runtimes-json", type=Path, help="Offline fixture; default is simctl list runtimes -j")
    args = parser.parse_args()
    if args.runtimes_json:
        installed = json.loads(args.runtimes_json.read_text(encoding="utf-8"))
    else:
        installed = json.loads(subprocess.check_output(
            ["xcrun", "simctl", "list", "runtimes", "-j"], text=True))
    report = inspect(args.runtime, installed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps({"runtime": report["runtime"], "version": report["version"],
                      "locales": {k: {"resources": v["resource_file_count"],
                                      "title_key_present": v["title_key_present"]}
                                  for k, v in report["locales"].items()}}, sort_keys=True))


if __name__ == "__main__":
    main()
