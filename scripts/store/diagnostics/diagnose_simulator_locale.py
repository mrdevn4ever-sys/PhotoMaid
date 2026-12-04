#!/usr/bin/env python3
"""One manual, read-only iOS system-locale experiment. Never builds/launches GaleriQ.

For de/ar/ja, compare the prior post-boot defaults+reboot method with writing
.GlobalPreferences.plist to a NEW disposable simulator before its first boot.
Only a standalone UI test observes unmodified Settings/SpringBoard; no testLanguage,
app launch arguments, Store fixture, PhotoKit deletion, or Apple credentials.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = Path(os.environ["RUNNER_TEMP"]) / "system-locale-diagnostic"
OUTPUT.mkdir(parents=True, exist_ok=True)
LOCALES = (("de", "de_DE"), ("ar", "ar_SA"), ("ja", "ja_JP"))
RUNTIME = "com.apple.CoreSimulator.SimRuntime.iOS-26-4"
TEST = "SystemLanguageUITests/SystemLanguageUITests/testSystemUIWithoutApplicationOrSettingsLanguageOverrides"


def record(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def run(*args: str | Path, output: Path | None = None, timeout: int = 900, check: bool = True,
        cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    cmd = [str(arg) for arg in args]
    result = subprocess.run(cmd, cwd=cwd, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=timeout)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(result.stdout, encoding="utf-8")
    print(f"{result.returncode}: {' '.join(cmd[:5])}" + (f" -> {output}" if output else ""), flush=True)
    if check and result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {' '.join(cmd[:5])}; log={output}; "
                           f"last output={result.stdout[-600:]}")
    return result


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preference_file(udid: str) -> Path:
    # A newly created CoreSimulator device has no running daemons. Verify the
    # exact owner/UDID before writing any path outside RUNNER_TEMP.
    assert re.fullmatch(r"[0-9A-Fa-f-]{36}", udid)
    path = Path.home() / "Library/Developer/CoreSimulator/Devices" / udid / "data/Library/Preferences/.GlobalPreferences.plist"
    assert path.parents[2].name == "data"
    return path


def file_preferences(path: Path) -> dict:
    if not path.is_file():
        return {"exists": False}
    data = path.read_bytes()
    try:
        parsed = plistlib.loads(data)
    except Exception as exc:
        return {"exists": True, "sha256": sha(path), "parse_error": str(exc)}
    return {"exists": True, "sha256": sha(path), "AppleLanguages": parsed.get("AppleLanguages"),
            "AppleLocale": parsed.get("AppleLocale"), "keys": sorted(parsed)}


def read_global(udid: str, folder: Path, suffix: str) -> dict:
    result = {}
    for key in ("AppleLanguages", "AppleLocale"):
        check = run("xcrun", "simctl", "spawn", udid, "defaults", "read", "-g", key,
                    output=folder / f"{suffix}-{key}.txt", timeout=120, check=False)
        result[key] = {"exit": check.returncode, "raw": check.stdout.strip()}
    record(folder / f"{suffix}-globals.json", result)
    return result


def is_exact(globals_: dict, language: str, locale: str) -> bool:
    # The raw defaults string remains in the artifact. This parser never accepts
    # language as an arbitrary substring/secondary AppleLanguages entry.
    raw = globals_["AppleLanguages"]["raw"]
    match = re.search(r"^\s*\(\s*([^,\s()]+)", raw)
    return (globals_["AppleLanguages"]["exit"] == 0 and match is not None
            and match.group(1).strip('"') == language
            and globals_["AppleLocale"]["exit"] == 0
            and globals_["AppleLocale"]["raw"].strip('"') == locale)


def boot(udid: str, folder: Path, label: str) -> None:
    run("xcrun", "simctl", "boot", udid, output=folder / f"{label}-boot.log", timeout=180)
    run("xcrun", "simctl", "bootstatus", udid, "-b", output=folder / f"{label}-bootstatus.log", timeout=600)


def write_preboot(udid: str, language: str, locale: str, folder: Path) -> None:
    path = preference_file(udid)
    # A fresh device can already have an OS-generated plist: preserve all other
    # keys. Abort rather than overwrite an unreadable/non-dictionary preference.
    before = file_preferences(path)
    record(folder / "pre-first-boot-plist-before.json", before)
    if path.exists():
        value = plistlib.loads(path.read_bytes())
        if not isinstance(value, dict):
            raise ValueError("Initial .GlobalPreferences.plist is not a dictionary")
    else:
        value = {}
    value.update(AppleLanguages=[language], AppleLocale=locale)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(plistlib.dumps(value, fmt=plistlib.FMT_BINARY))
    written = file_preferences(path)
    record(folder / "pre-first-boot-plist-written.json", written)
    if written["AppleLanguages"] != [language] or written["AppleLocale"] != locale:
        raise ValueError("Pre-first-boot preference write did not persist")


def build_probe() -> Path:
    project = Path(os.environ["RUNNER_TEMP"]) / "system-language-probe-work"
    project.mkdir(exist_ok=True)
    for file in ("project.yml", "SystemLanguageUITests.swift", "ProbeHost.swift"):
        shutil.copyfile(HERE / file, project / file)
    run("xcodegen", "generate", cwd=project, output=OUTPUT / "xcodegen.log", timeout=300)
    derived = project / "derived"
    run("xcodebuild", "-project", project / "SystemLanguageDiagnostics.xcodeproj",
        "-scheme", "SystemLanguageUITests", "-destination", "generic/platform=iOS Simulator",
        "-derivedDataPath", derived, "-enableCodeCoverage", "NO",
        "CODE_SIGNING_ALLOWED=YES", "CODE_SIGN_IDENTITY=-", "CODE_SIGNING_REQUIRED=YES",
        "build-for-testing", cwd=project,
        output=OUTPUT / "probe-build.log", timeout=1200)
    configs = list((derived / "Build/Products").glob("*.xctestrun"))
    if len(configs) != 1:
        raise RuntimeError(f"Expected one standalone QA-only xctestrun; got {len(configs)}")
    return configs[0]


def ui_probe(udid: str, folder: Path, config: Path) -> dict:
    bundle = folder / "system-ui.xcresult"
    test = run("xcodebuild", "-xctestrun", config, "-destination", f"id={udid}",
               "-parallel-testing-enabled", "NO", "-maximum-concurrent-test-simulator-destinations", "1",
               "-only-testing:" + TEST, "-resultBundlePath", bundle,
               "CODE_SIGNING_ALLOWED=YES", "CODE_SIGN_IDENTITY=-", "CODE_SIGNING_REQUIRED=YES",
               "test-without-building",
               output=folder / "system-ui-test.log", timeout=900, check=False)
    details = {"exit": test.returncode, "test": TEST,
               "explicit_testLanguage_or_testRegion": False,
               "test_application": "com.apple.Preferences", "app_or_settings_launch_arguments": []}
    if bundle.exists():
        summary = run("xcrun", "xcresulttool", "get", "test-results", "summary", "--path", bundle,
                      output=folder / "system-ui-summary.json", timeout=120, check=False)
        exported = run("xcrun", "xcresulttool", "export", "attachments", "--path", bundle,
                       "--output-path", folder / "attachments", timeout=180, check=False)
        details.update(summary_exit=summary.returncode, attachments_exit=exported.returncode)
        # Keep the raw xcresult only when the export failed; normally retain the
        # test summary, extracted AX/screenshots and full test log, not six bundles.
        if (summary.returncode == 0 and exported.returncode == 0
                and (folder / "attachments").is_dir()
                and any((folder / "attachments").rglob("*"))):
            shutil.rmtree(bundle)
    record(folder / "ui-probe.json", details)
    return details


def one_case(method: str, language: str, locale: str, config: Path | None) -> dict:
    folder = OUTPUT / f"{language}-{method}"
    folder.mkdir(parents=True, exist_ok=True)
    status = {"method": method, "language": language, "AppleLocale": locale,
              "runtime": RUNTIME, "system_ui_language": "NOT RUN; inspect raw AX/screenshots",
              "photos_dialog_language": "NOT RUN; this is not a Full-Smoke"}
    udid = None
    try:
        # No erase/reuse: the plist path is written only on this exact fresh UDID.
        result = run("xcrun", "simctl", "create", f"GaleriQ QA {method} {language}",
                     "com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro", RUNTIME,
                     output=folder / "create.log", timeout=180)
        udid = result.stdout.strip().splitlines()[-1]
        assert re.fullmatch(r"[0-9A-Fa-f-]{36}", udid)
        status["udid"] = udid
        if method == "pre-first-boot-plist":
            write_preboot(udid, language, locale, folder)
            boot(udid, folder, "first")
        else:
            boot(udid, folder, "initial-English")
            run("xcrun", "simctl", "spawn", udid, "defaults", "write", "-g", "AppleLanguages",
                "-array", language, output=folder / "write-language.log", timeout=120)
            run("xcrun", "simctl", "spawn", udid, "defaults", "write", "-g", "AppleLocale",
                "-string", locale, output=folder / "write-locale.log", timeout=120)
            read_global(udid, folder, "before-reboot")
            run("xcrun", "simctl", "shutdown", udid, output=folder / "shutdown.log", timeout=180)
            boot(udid, folder, "after-reboot")
        path = preference_file(udid)
        record(folder / "after-boot-plist.json", file_preferences(path))
        current = read_global(udid, folder, "after-boot")
        status["defaults_primary_and_locale_exact"] = is_exact(current, language, locale)
        sim_root = run("xcrun", "simctl", "getenv", udid, "SIMULATOR_ROOT",
                       output=folder / "simulator-root.txt", timeout=120).stdout.strip()
        status["simulator_root"] = sim_root
        if not (OUTPUT / "system-resource-inventory.json").exists():
            try:
                resources(sim_root)
            except Exception:
                (OUTPUT / "resource-scan-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        if config is not None:
            status["ui_probe"] = ui_probe(udid, folder, config)
        else:
            status["ui_probe"] = {"status": "NOT RUN; standalone test build failed"}
            # Even if XCTest cannot run, get actual no-override Settings pixels.
            run("xcrun", "simctl", "launch", udid, "com.apple.Preferences",
                output=folder / "launch-settings.log", check=False, timeout=120)
        run("xcrun", "simctl", "io", udid, "screenshot", folder / "foreground-after-test.png",
            output=folder / "screenshot.log", timeout=120, check=False)
        current = read_global(udid, folder, "after-test")
        status["post-test_globals_exact"] = is_exact(current, language, locale)
        if not status["defaults_primary_and_locale_exact"] or not status["post-test_globals_exact"]:
            status["status"] = "FAIL; defaults readback differs"
        elif status["ui_probe"].get("exit") != 0:
            status["status"] = "FAIL; UI probe did not complete; check screenshots/resources"
        else:
            status["status"] = "DIAGNOSTIC RECORDED; visual/language verdict needs raw AX/pixel inspection"
    except Exception as exc:
        status["status"] = "FAIL; setup or probe exception"
        status["error"] = str(exc)
        (folder / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        record(folder / "case.json", status)
        if udid:
            run("xcrun", "simctl", "shutdown", udid, output=folder / "cleanup-shutdown.log",
                check=False, timeout=180)
            run("xcrun", "simctl", "delete", udid, output=folder / "cleanup-delete.log",
                check=False, timeout=180)
    return status


def resources(root_text: str) -> None:
    root = Path(root_text)
    report = {"root": root_text, "exists": root.is_dir(), "scope": "selected installed OS bundles only; non-match cannot prove source"}
    if not root.is_dir():
        record(OUTPUT / "system-resource-inventory.json", report)
        return
    candidates = [root / "System/Library/Frameworks/Photos.framework",
                  root / "System/Library/Frameworks/PhotosUI.framework",
                  root / "System/Library/Frameworks/UIKit.framework",
                  root / "System/Library/CoreServices/SpringBoard.app",
                  root / "Applications/Preferences.app", root / "Applications/MobileSlideShow.app"]
    private = root / "System/Library/PrivateFrameworks"
    if private.is_dir():
        for pattern in ("Photo*.framework", "*Photos*.framework", "SpringBoard*.framework", "UIKitCore.framework"):
            candidates.extend(private.glob(pattern))
    matches = []
    for candidate in sorted(set(candidates)):
        if not candidate.is_dir():
            continue
        info = None
        for path in (candidate / "Info.plist", candidate / "Resources/Info.plist"):
            if path.is_file():
                try:
                    parsed = plistlib.loads(path.read_bytes())
                    info = {key: parsed.get(key) for key in ("CFBundleIdentifier", "CFBundleDevelopmentRegion", "CFBundleLocalizations")}
                except Exception as exc:
                    info = {"parse_error": str(exc)}
                break
        lproj = sorted(p for p in candidate.rglob("*.lproj") if p.is_dir())
        row = {"bundle": str(candidate.relative_to(root)), "info": info,
               "lproj_relative_paths": [str(p.relative_to(candidate)) for p in lproj], "target_resources": {}}
        for code in ("en", "de", "ar", "ja"):
            files = [file for folder in lproj if folder.name == f"{code}.lproj"
                     for file in folder.rglob("*") if file.is_file() and file.suffix in (".strings", ".stringsdict", ".loctable")]
            row["target_resources"][code] = {"count": len(files), "sample": [str(f.relative_to(candidate)) for f in files[:40]]}
            for file in files:
                # A compiled .strings plist is not reliably decoded by text grep.
                try:
                    values = plistlib.loads(file.read_bytes())
                except (ValueError, TypeError, OSError, plistlib.InvalidFileException):
                    decoded = subprocess.run(["plutil", "-convert", "json", "-o", "-", str(file)],
                                             capture_output=True, text=True, timeout=15)
                    try:
                        values = json.loads(decoded.stdout) if decoded.returncode == 0 else {}
                    except (ValueError, TypeError):
                        values = {}
                if isinstance(values, dict):
                    for key, val in values.items():
                        keystr, valstr = str(key), str(val)
                        if (re.search(r"allow.{0,50}delete|recently deleted|these photos will be deleted", keystr + " " + valstr, re.I)
                                or ("photo" in (keystr + valstr).lower() and "delet" in (keystr + valstr).lower())):
                            matches.append({"bundle": row["bundle"], "locale": code, "file": str(file.relative_to(candidate)),
                                            "key": keystr[:250], "value": valstr[:400], "sha256": sha(file)})
        report.setdefault("bundles", []).append(row)
    report["candidate_match_count"] = len(matches)
    report["candidate_matches"] = matches[:150]
    report["candidate_matches_truncated"] = len(matches) > 150
    record(OUTPUT / "system-resource-inventory.json", report)


def main() -> int:
    run("xcodebuild", "-version", output=OUTPUT / "xcode.txt")
    runtimes = json.loads(run("xcrun", "simctl", "list", "runtimes", "-j",
                              output=OUTPUT / "installed-runtimes.json").stdout)["runtimes"]
    if len([row for row in runtimes if row.get("identifier") == RUNTIME and row.get("isAvailable")]) != 1:
        raise ValueError("Exact installed iOS 26.4 runtime unavailable; no substitution permitted")
    device_types = json.loads(run("xcrun", "simctl", "list", "devicetypes", "-j",
                                   output=OUTPUT / "device-types.json").stdout)["devicetypes"]
    if not any(row.get("identifier") == "com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro" for row in device_types):
        raise ValueError("Real iPhone 17 Pro simulator type unavailable")
    config = None
    try:
        config = build_probe()
    except Exception:
        (OUTPUT / "probe-build-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
    results = []
    for language, locale in LOCALES:
        for method in ("post-boot-defaults-reboot", "pre-first-boot-plist"):
            row = one_case(method, language, locale, config)
            results.append(row)
            record(OUTPUT / "diagnostic-summary.json", {"runtime": RUNTIME, "results": results,
                   "cases_expected": 6, "cases_recorded": len(results), "qa_only": True,
                   "probe_build": "PASS" if config else "FAIL", "system_dialog": "NOT RUN",
                   "store_exports": "NOT RUN", "apple_upload": "NOT RUN"})
    return 0 if len(results) == 6 and all(r["status"].startswith("DIAGNOSTIC RECORDED") for r in results) else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        (OUTPUT / "fatal.txt").write_text(traceback.format_exc(), encoding="utf-8")
        traceback.print_exc()
        raise SystemExit(1)
