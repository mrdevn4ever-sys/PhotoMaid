#if QA_FIXTURES && targetEnvironment(simulator)
import CryptoKit
import Foundation
import SwiftUI
import UIKit

/// Resource-only standalone QA app, never linked into GaleriQ.
/// Public Bundle/Locale APIs; no framework code loading or permission request.
@main
@MainActor
struct PermissionResolutionHost: App {
    private let payload: String

    init() {
        do {
            let inputURL = try Self.unwrap(Bundle.main.url(forResource: "resolution-input", withExtension: "json"))
            let inputData = try Data(contentsOf: inputURL)
            let input = try Self.unwrap(JSONSerialization.jsonObject(with: inputData) as? [String: Any])
            let targets = try Self.unwrap(input["targets"] as? [[String: Any]])
            // A simulator process is not chrooted: literal /System can open
            // the macOS host bundle. Observe the real simulator root and bind
            // it independently to simctl's installed-runtime inventory.
            let simulatorRoot = try Self.unwrap(ProcessInfo.processInfo.environment["SIMULATOR_ROOT"])
            let expectedRoot = try Self.unwrap(input["runtime_resource_root"] as? String)
            guard simulatorRoot == expectedRoot else { throw CocoaError(.fileReadInvalidFileName) }
            let family = simulatorRoot + "/System/Library/PrivateFrameworks/TCC.framework"
            let bundle = try Self.unwrap(Bundle(path: family))
            let available = bundle.localizations.sorted()
            guard !available.isEmpty else { throw CocoaError(.fileReadNoSuchFile) }
            let keys = ["REQUEST_ACCESS_FULL_kTCCServicePhotos_FULL",
                        "REMINDER_REQUEST_ACCESS_ALLOW_kTCCServicePhotos",
                        "REQUEST_ACCESS_LIMITED_kTCCServicePhotos_FULL",
                        "REQUEST_ACCESS_DENY_kTCCServicePhotos",
                        "REQUEST_ACCESS_SERVICE_kTCCServicePhotos_FULL"]
            var rows: [[String: Any]] = []
            var errors: [[String: String]] = []
            for target in targets {
                let store = try Self.unwrap(target["store_locale"] as? String)
                let language = try Self.unwrap(target["language"] as? String)
                let appleLocale = try Self.unwrap(target["apple_locale"] as? String)
                // These are two explicit API experiments, not a claim that
                // either one proves SpringBoard's actual language selection.
                let cases = [("language-only", language),
                             ("canonical-regional-language", Locale.canonicalLanguageIdentifier(from: appleLocale))]
                for (kind, preference) in cases {
                    var phase = "preferred-localizations"
                    var selectedEvidence = ""
                    var resourceEvidence = ""
                    do {
                        let preferred = Bundle.preferredLocalizations(from: available, forPreferences: [preference])
                        let selected = try Self.unwrap(preferred.first)
                        selectedEvidence = selected
                        phase = "resource-url"
                        let url = try Self.unwrap(bundle.url(forResource: "Localizable", withExtension: "strings",
                                                            subdirectory: nil, localization: selected))
                        resourceEvidence = url.path
                        guard url.path.hasPrefix(family + "/") else { throw CocoaError(.fileReadInvalidFileName) }
                        phase = "resource-bytes"
                        let bytes = try Data(contentsOf: url)
                        phase = "resource-plist"
                        let table = try Self.unwrap(PropertyListSerialization.propertyList(from: bytes, format: nil) as? [String: Any])
                        var values: [String: String] = [:]
                        for key in keys {
                            phase = "resource-key:" + key
                            values[key] = try Self.unwrap(table[key] as? String)
                        }
                        rows.append(["target": target, "mode": kind, "preferences": [preference],
                                     "preferredLocalizations": preferred, "selectedLocalization": selected,
                                     "resourcePath": url.path, "resourceSHA256": Self.hash(bytes), "values": values])
                    } catch {
                        errors.append(["store_locale": store, "language": language, "mode": kind,
                                       "preference": preference, "phase": phase,
                                       "selectedLocalization": selectedEvidence, "resourcePath": resourceEvidence,
                                       "error": String(describing: error)])
                    }
                }
            }
            let result: [String: Any] = [
                "schema": 2, "status": errors.isEmpty ? "RESOURCE_RESOLUTION_OBSERVED" : "PARTIAL_RESOURCE_RESOLUTION",
                "scope": "Public iOS Bundle resolution only, not a native permission dialog or authorized capture map",
                "input": input, "inputSHA256": Self.hash(inputData),
                "arguments": ProcessInfo.processInfo.arguments,
                "systemVersion": UIDevice.current.systemVersion,
                "processLocale": Locale.current.identifier, "processPreferredLanguages": Locale.preferredLanguages,
                "simulatorRoot": simulatorRoot, "bundlePath": bundle.bundlePath, "availableLocalizations": available,
                "observedAt": Date().timeIntervalSince1970, "rows": rows, "errors": errors,
                "nativePermissionRoute": "NOT RUN", "effectiveFullPhotosAccess": "NOT RUN",
                "captureUseAuthorized": false, "appleAccountAccess": false]
            guard JSONSerialization.isValidJSONObject(result) else { throw CocoaError(.propertyListWriteInvalid) }
            let data = try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys, .prettyPrinted])
            let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            try data.write(to: documents.appendingPathComponent("resource-resolution.json"), options: .atomic)
            payload = String(decoding: data, as: UTF8.self)
        } catch {
            var failure: [String: Any] = ["schema": 2, "status": "NATIVE_RESOURCE_ERROR",
                "phase": "native-resource-observation",
                "scope": "Raw standalone error only; not a resource or permission PASS",
                "error": String(describing: error), "observedAt": Date().timeIntervalSince1970,
                "arguments": ProcessInfo.processInfo.arguments, "captureUseAuthorized": false,
                "nativePermissionRoute": "NOT RUN", "appleAccountAccess": false]
            failure["simulatorRoot"] = ProcessInfo.processInfo.environment["SIMULATOR_ROOT"] ?? "UNAVAILABLE"
            failure["systemVersion"] = UIDevice.current.systemVersion
            if let inputURL = Bundle.main.url(forResource: "resolution-input", withExtension: "json"),
               let inputData = try? Data(contentsOf: inputURL) {
                failure["inputSHA256"] = Self.hash(inputData)
            }
            if let data = try? JSONSerialization.data(withJSONObject: failure, options: [.sortedKeys, .prettyPrinted]),
               let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first {
                // Best effort only: an unavailable Documents folder cannot be
                // represented as a successful native observation.
                try? data.write(to: documents.appendingPathComponent("resource-resolution-error.json"), options: .atomic)
            }
            payload = "PERMISSION_RESOURCE_PROBE_ERROR: \(error)"
        }
    }

    private static func unwrap<T>(_ value: T?) throws -> T {
        guard let value else { throw CocoaError(.coderValueNotFound) }
        return value
    }
    private static func hash(_ data: Data) -> String {
        SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }
    var body: some Scene {
        WindowGroup {
            ScrollView { Text(payload).font(.caption.monospaced()).accessibilityIdentifier("permission.resource.result") }
        }
    }
}
#endif
