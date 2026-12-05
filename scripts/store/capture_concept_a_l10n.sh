#!/bin/bash
# Konzept A, lokalisiert: echte App-Screens für EINE App-Sprache auf einem frischen Wegwerf-Simulator (iPhone 17 Pro).
# Aufruf: capture_concept_a_l10n.sh <sprache> <derivedData> <fixture-ordner> <ausgabe-ordner>
# Die Systemsprache des Simulators bleibt Englisch; nur die App läuft in <sprache> (-AppleLanguages).
set -uo pipefail
lang="$1"; derived="$2"; fixture="$3"; out="$4"
[[ "$lang" =~ ^[a-z]{2,3}(-[A-Za-z]{2,4})?$ ]] || { echo "Ungültige Sprache: $lang" >&2; exit 2; }
mkdir -p "$out"
app="$derived/Build/Products/Debug-iphonesimulator/PhotoMaid.app"

runtime=$(xcrun simctl list runtimes -j | python3 -c '
import json,sys
rs=[r for r in json.load(sys.stdin)["runtimes"] if r["isAvailable"] and r["name"].startswith("iOS 26")]
pref=[r for r in rs if r["name"]=="iOS 26.2"]
print((pref or sorted(rs,key=lambda r:[int(x) for x in r["version"].split(".")]))[-1]["identifier"])')
device=$(xcrun simctl list devicetypes -j | python3 -c 'import sys,json; print(next(x["identifier"] for x in json.load(sys.stdin)["devicetypes"] if x["name"]=="iPhone 17 Pro"))')
udid=$(xcrun simctl create "PhotoMaid Store $lang" "$device" "$runtime")
echo "$lang · $runtime · $udid" | tee "$out/simulator.txt"
cleanup() { kill "${recorder:-0}" 2>/dev/null; wait "${recorder:-0}" 2>/dev/null; xcrun simctl shutdown "$udid" >/dev/null 2>&1; xcrun simctl delete "$udid" >/dev/null 2>&1; }
trap cleanup EXIT

xcrun simctl boot "$udid" && xcrun simctl bootstatus "$udid" -b >/dev/null
xcrun simctl shutdown "$udid"
python3 scripts/store/empty_simulator_photos.py "$udid"
xcrun simctl boot "$udid" && xcrun simctl bootstatus "$udid" -b >/dev/null
xcrun simctl ui "$udid" appearance dark
xcrun simctl status_bar "$udid" override --time '9:41' --dataNetwork wifi --wifiMode active --wifiBars 3 \
  --cellularMode active --cellularBars 4 --batteryState discharging --batteryLevel 100
# Testdaten in der Reihenfolge des Fixture-Manifests (Fotos, Duplikate, Serie, zwei große Videos)
python3 -c 'import json,sys
for row in json.load(open(sys.argv[1]+"/fixture-manifest.json"))["records"]: print(row["file"])' "$fixture" > "$out/fixture-files.txt"
count=$(wc -l < "$out/fixture-files.txt" | tr -d ' ')
[ "$count" -ge 30 ] || { echo "Fixture unvollständig: $count Dateien" >&2; exit 3; }
while IFS= read -r file; do   # macOS-bash 3.2: kein mapfile
  xcrun simctl addmedia "$udid" "$fixture/$file" || { echo "addmedia fehlgeschlagen: $file" >&2; exit 3; }
done < "$out/fixture-files.txt"
xcrun simctl install "$udid" "$app"
xcrun simctl privacy "$udid" grant photos com.mrdevn4ever.photomaid

python3 scripts/store/record_controller.py "$udid" "$out" > "$out/recorder.log" 2>&1 &
recorder=$!
TEST_RUNNER_STORE_CAPTURE_LOCALE="$lang" TEST_RUNNER_STORE_CAPTURE_DIR="$out" xcodebuild \
  -project PhotoMaid.xcodeproj -scheme PhotoMaid -destination "id=$udid" -derivedDataPath "$derived" \
  -parallel-testing-enabled NO -maximum-concurrent-test-simulator-destinations 1 -enableCodeCoverage NO \
  -resultBundlePath "$out/capture.xcresult" \
  -test-timeouts-enabled YES -default-test-execution-time-allowance 2400 -maximum-test-execution-time-allowance 3000 \
  CODE_SIGNING_ALLOWED=YES CODE_SIGN_IDENTITY=- CODE_SIGNING_REQUIRED=YES -skipPackagePluginValidation -skipMacroValidation \
  -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test07ConceptALocalized test-without-building > "$out/tests.log" 2>&1
status=$?
grep -E "error:|Test Case .*(passed|failed)|\*\* TEST" "$out/tests.log" | tail -20
if [ "$status" != 0 ]; then
  xcrun xcresulttool export attachments --path "$out/capture.xcresult" --output-path "$out/diagnostics" >/dev/null 2>&1 || true
  xcrun simctl spawn "$udid" log show --last 60m --style compact --predicate 'process == "PhotoMaid"' > "$out/app.log" 2>/dev/null || true
  # Diagnose direkt ins Job-Log (Artefakte sind nicht überall abrufbar)
  echo "--- Diagnose $lang: Test-Log (Auszug)"
  grep -n -E "KONZEPT-A-DIAGNOSE|error:|Assertion|t = .*(Tap|Find|Wait)" "$out/tests.log" | tail -40
  awk '/KONZEPT-A-DIAGNOSE/{f=1} f{print; if (++n>80) exit}' "$out/tests.log"
  echo "--- Diagnose $lang: App-Log (Fehler/Concept A)"
  grep -i -E "concept|store-capture|error|fault" "$out/app.log" | tail -30
  echo "--- Diagnose $lang: Aufnahme-Controller"
  tail -15 "$out/recorder.log" 2>/dev/null; kill -0 "$recorder" 2>/dev/null && echo "Controller läuft" || echo "Controller beendet"
  ls "$out/screenshots" 2>/dev/null | tr '\n' ' '; echo
fi
rm -rf "$out/capture.xcresult"
echo "$status" > "$out/exit"
exit "$status"
