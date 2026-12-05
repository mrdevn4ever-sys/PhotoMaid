import XCTest

/// Native observations only: a passing test is not calendar/Store acceptance.
@MainActor
final class CalendarProbeUITests: XCTestCase {
    private func keep(_ name: String, _ application: XCUIApplication) {
        let text = XCTAttachment(data: Data(application.debugDescription.utf8), uniformTypeIdentifier: "public.plain-text")
        text.name = name + "-AX"; text.lifetime = .keepAlways; add(text)
        let image = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        image.name = name; image.lifetime = .keepAlways; add(image)
        print("BEGIN_\(name)_AX\n\(application.debugDescription)\nEND_\(name)_AX")
    }

    private func foundation(captureArguments: Bool) throws {
        let app = XCUIApplication()
        app.launchArguments = captureArguments
            ? ["-qa-probe-mode", "capture-arguments", "-AppleLanguages", "(ar)", "-AppleLocale", "ar_SA"]
            : ["-qa-probe-mode", "no-override"]
        XCTAssertTrue(app.launchEnvironment.isEmpty)
        app.launch()
        let result = app.staticTexts["calendar.probe.result"]
        XCTAssertTrue(result.waitForExistence(timeout: 30))
        keep(captureArguments ? "Foundation-capture-arguments" : "Foundation-no-override", app)
        let raw = try XCTUnwrap(result.value as? String)
        let evidence = XCTAttachment(data: Data(raw.utf8), uniformTypeIdentifier: "public.json")
        evidence.name = captureArguments ? "foundation-capture-arguments" : "foundation-no-override"
        evidence.lifetime = .keepAlways; add(evidence)
        let value = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(raw.utf8)) as? [String: Any])
        XCTAssertEqual(value["schema"] as? Int, 1)
        XCTAssertEqual((value["rows"] as? [[String: Any]])?.count, 4)
        app.terminate()
    }

    func test00FoundationWithoutLanguageOverrides() throws { try foundation(captureArguments: false) }
    func test01FoundationWithExistingCaptureArguments() throws { try foundation(captureArguments: true) }

    func test02SettingsCalendarWithoutOverrides() {
        let springBoard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        keep("SpringBoard-before-calendar-Settings", springBoard)
        let settings = XCUIApplication(bundleIdentifier: "com.apple.Preferences")
        XCTAssertTrue(settings.launchArguments.isEmpty)
        XCTAssertTrue(settings.launchEnvironment.isEmpty)
        settings.launch()
        XCTAssertTrue(settings.wait(for: .runningForeground, timeout: 30))
        keep("Settings-calendar-root-no-override", settings)
        // General is independently observed in actual ar/de/ja Settings AX.
        // Later route IDs are hypotheses: inspect them only if truly present,
        // otherwise preserve the full actual tree and stop, never guess labels.
        for identifier in ["com.apple.settings.general", "INTERNATIONAL", "CALENDAR"] {
            let matches = settings.buttons.matching(identifier: identifier)
            guard matches.count == 1, matches.element.isHittable else {
                print("CALENDAR_SETTINGS_ROUTE_NOT_REACHED: \(identifier)")
                keep("Settings-route-stopped-\(identifier)", settings)
                return
            }
            let target = matches.element
            guard !target.label.isEmpty else {
                print("CALENDAR_SETTINGS_ROUTE_LABEL_MISSING: \(identifier)")
                return
            }
            let prior = settings.navigationBars.firstMatch.label
            print("CALENDAR_SETTINGS_OBSERVED_TAP: \(identifier) label=\(target.label) frame=\(target.frame)")
            target.tap()
            let deadline = Date().addingTimeInterval(15)
            while settings.navigationBars.firstMatch.label == prior && Date() < deadline {
                Thread.sleep(forTimeInterval: 0.1)
            }
            keep("Settings-after-\(identifier)", settings)
        }
        print("CALENDAR_SETTINGS_SELECTION_REQUIRES_RAW_AX_AND_PIXEL_REVIEW")
    }
}