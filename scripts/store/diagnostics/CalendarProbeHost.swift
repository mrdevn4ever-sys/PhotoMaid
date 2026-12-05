import Foundation
import SwiftUI

/// Standalone QA host; never linked into GaleriQ or used as a Store source.
@main
@MainActor
struct CalendarProbeHost: App {
    private let payload: String

    init() {
        do {
            let arguments = ProcessInfo.processInfo.arguments
            let mode = arguments.contains("capture-arguments") ? "capture-arguments" : "no-override"
            let bindingURL = Bundle.main.url(forResource: "source-binding", withExtension: "json")!
            let binding = try JSONSerialization.jsonObject(with: Data(contentsOf: bindingURL))
            let rows: [[String: Any]] = [11, 10, 9, 8].map { month in
                let key = MonthKey(year: 2026, month: month)
                let formatter = DateFormatter()
                formatter.locale = Locale.current
                formatter.setLocalizedDateFormatFromTemplate("LLLLyyyy")
                return ["monthKey": key.description, "sectionYear": key.year,
                        "actualMonthTextTitle": MonthText.title(key),
                        "formatterCalendar": String(describing: formatter.calendar.identifier),
                        "formatterPattern": formatter.dateFormat ?? "",
                        "dateEpoch": key.firstDay.startOfDay(in: .autoupdatingCurrent).timeIntervalSince1970]
            }
            let result: [String: Any] = [
                "schema": 1, "scope": "Standalone iOS Foundation diagnostic; not GaleriQ capture approval",
                "mode": mode, "arguments": arguments,
                "locale": Locale.current.identifier,
                "autoupdatingLocale": Locale.autoupdatingCurrent.identifier,
                "preferredLanguages": Locale.preferredLanguages,
                "bundlePreferredLocalizations": Bundle.main.preferredLocalizations,
                "currentCalendar": String(describing: Calendar.current.identifier),
                "autoupdatingCalendar": String(describing: Calendar.autoupdatingCurrent.identifier),
                "defaultsAppleLanguages": UserDefaults.standard.object(forKey: "AppleLanguages") ?? NSNull(),
                "defaultsAppleLocale": UserDefaults.standard.object(forKey: "AppleLocale") ?? NSNull(),
                "defaultsAppleCalendar": UserDefaults.standard.object(forKey: "AppleCalendar") ?? NSNull(),
                "timeZone": TimeZone.autoupdatingCurrent.identifier,
                "sourceBinding": binding, "rows": rows]
            guard JSONSerialization.isValidJSONObject(result) else { throw CocoaError(.propertyListWriteInvalid) }
            let data = try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys, .prettyPrinted])
            let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first!
            try data.write(to: folder.appendingPathComponent("foundation-\(mode).json"), options: .atomic)
            payload = String(decoding: data, as: UTF8.self)
        } catch {
            payload = "CALENDAR_PROBE_ERROR: \(error)"
        }
    }

    var body: some Scene {
        WindowGroup {
            ScrollView {
                Text(payload).font(.caption.monospaced())
                    .accessibilityIdentifier("calendar.probe.result")
                    .accessibilityValue(payload)
            }
        }
    }
}