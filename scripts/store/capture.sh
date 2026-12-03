#!/bin/bash
set -euo pipefail
udid="$1"; derived="$2"; out="$3"
mkdir -p "$out"
python3 scripts/store/record_controller.py "$udid" "$out" > "$out/recorder.log" 2>&1 &
recorder=$!
trap 'kill "$recorder" 2>/dev/null || true; wait "$recorder" 2>/dev/null || true' EXIT
test_locale_args=()
cases=(-only-testing:PhotoMaidUITests/AppStoreCaptureTests/test00EveryPageInDarkMode
       -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test01DetailPagesInDarkMode
       -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test10AppPreviewReview
       -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test20AppPreviewStudio
       -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test30AppPreviewVault)
if [ "$CAPTURE_MODE" = screenshots ]; then
  cases=(-only-testing:PhotoMaidUITests/AppStoreCaptureTests/test00EveryPageInDarkMode
         -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test01DetailPagesInDarkMode)
elif [ "$CAPTURE_MODE" = previews ]; then
  cases=(-only-testing:PhotoMaidUITests/AppStoreCaptureTests/test05PrepareMediaForPreviews
         -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test10AppPreviewReview
         -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test20AppPreviewStudio
         -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test30AppPreviewVault)
elif [ "$CAPTURE_MODE" = refresh ]; then
  cases=(-only-testing:PhotoMaidUITests/AppStoreCaptureTests/test06CurrentStoreScreenshots
         -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test10AppPreviewReview
         -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test20AppPreviewStudio
         -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test30AppPreviewVault
         -only-testing:PhotoMaidUITests/AppStoreCaptureTests/test40AppPreviewPhotoGames)
elif [ "$CAPTURE_MODE" = refresh-screenshots ]; then
  cases=(-only-testing:PhotoMaidUITests/AppStoreCaptureTests/test06CurrentStoreScreenshots)
elif [ "$CAPTURE_MODE" = concept-a ]; then
  [ "$CAPTURE_LOCALE" = en ] || { printf '%s\n' 'Concept A is en-US only'; exit 2; }
  cases=(-only-testing:PhotoMaidUITests/AppStoreCaptureTests/test07ConceptAStoreScreenshots)
elif [ "$CAPTURE_MODE" = concept-a-v4 ]; then
  [ "$CAPTURE_LOCALE" = en ] || { printf '%s\n' 'Concept A v4 is en-US only'; exit 2; }
  cases=(-only-testing:PhotoMaidUITests/AppStoreCaptureTests/test08ConceptAV4StoreScreenshots)
elif [ "$CAPTURE_MODE" = concept-a-l10n ]; then
  [ -n "${CAPTURE_STORE_LOCALE:-}" ] && [ -n "${CAPTURE_APPLE_LOCALE:-}" ] &&
    [ -f "${CAPTURE_FIXTURE_MANIFEST:-/nonexistent}" ] || { printf '%s\n' 'Exact Store/region/fixture pins required'; exit 2; }
  python3 scripts/store/concept_a_locales.py resolve "$CAPTURE_STORE_LOCALE" > "$out/locale-map.json"
  python3 - "$out/locale-map.json" "$CAPTURE_LOCALE" "$CAPTURE_APPLE_LOCALE" <<'PY'
import json,sys
row=json.load(open(sys.argv[1],encoding='utf-8'))
if (row['language'],row['apple_locale']) != tuple(sys.argv[2:]):
    raise SystemExit('Noncanonical or mismatched localized capture pins')
PY
  # The scheme defaults to de/DE. App arguments and simulator globals do not
  # bind the XCTest runner or the system service presenting PhotoKit dialogs.
  # Override only this explicit localized QA scenario; preserve legacy modes.
  capture_region=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1],encoding="utf-8"))["region"])' "$out/locale-map.json")
  test_locale_args=(-testLanguage "$CAPTURE_LOCALE" -testRegion "$capture_region")
  cases=(-only-testing:PhotoMaidUITests/AppStoreCaptureTests/test09ConceptALocalizedStoreScreenshots)
fi
set +e
TEST_RUNNER_STORE_CAPTURE_LOCALE="$CAPTURE_LOCALE" TEST_RUNNER_STORE_CAPTURE_DIR="$out" \
TEST_RUNNER_STORE_CAPTURE_STORE_LOCALE="${CAPTURE_STORE_LOCALE:-}" \
TEST_RUNNER_STORE_CAPTURE_APPLE_LOCALE="${CAPTURE_APPLE_LOCALE:-}" \
TEST_RUNNER_STORE_CAPTURE_FIXTURE_MANIFEST="${CAPTURE_FIXTURE_MANIFEST:-}" xcodebuild \
  -project PhotoMaid.xcodeproj -scheme PhotoMaid -destination "id=$udid" -derivedDataPath "$derived" \
  -parallel-testing-enabled NO -maximum-concurrent-test-simulator-destinations 1 \
  -enableCodeCoverage NO -resultBundlePath "$out/capture.xcresult" \
  -test-timeouts-enabled YES -default-test-execution-time-allowance 2700 -maximum-test-execution-time-allowance 3600 \
  CODE_SIGNING_ALLOWED=YES CODE_SIGN_IDENTITY=- CODE_SIGNING_REQUIRED=YES \
  -skipPackagePluginValidation -skipMacroValidation "${test_locale_args[@]}" "${cases[@]}" test-without-building > "$out/tests.log" 2>&1
status=$?
set -e
container=$(xcrun simctl get_app_container "$udid" com.mrdevn4ever.photomaid data 2>/dev/null || true)
[ ! -f "$container/Documents/store-library.json" ] || cp "$container/Documents/store-library.json" "$out/library.json"
if [ "$CAPTURE_MODE" = concept-a ] || [ "$CAPTURE_MODE" = concept-a-v4 ] || [ "$CAPTURE_MODE" = concept-a-l10n ]; then
  mkdir -p "$out/branding"
  [ ! -f "$container/Documents/store-concept-a-wordmark.png" ] || cp "$container/Documents/store-concept-a-wordmark.png" "$out/branding/native-wordmark.png"
  [ ! -f "$container/Documents/store-concept-a-wordmark.json" ] || cp "$container/Documents/store-concept-a-wordmark.json" "$out/branding/native-wordmark.json"
  [ ! -f "$container/Documents/store-concept-a-library.json" ] || cp "$container/Documents/store-concept-a-library.json" "$out/concept-a-library.json"
fi
xcrun xcresulttool get test-results summary --path "$out/capture.xcresult" > "$out/summary.json" || true
xcrun xcresulttool get test-results tests --path "$out/capture.xcresult" > "$out/tests.json" || true
xcrun simctl spawn "$udid" log show --last 90m --style compact --predicate 'process == "PhotoMaid"' > "$out/app.log" || true
if [ "$status" != 0 ]; then
  mkdir -p "$out/diagnostics/crashes"
  for report in "$HOME/Library/Logs/DiagnosticReports"/PhotoMaid*.ips; do
    [ ! -f "$report" ] || cp "$report" "$out/diagnostics/crashes/"
  done
  xcrun xcresulttool export attachments --path "$out/capture.xcresult" --output-path "$out/diagnostics" || true
  tail -100 "$out/tests.log"
fi
exit "$status"
