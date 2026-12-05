import XCTest

/// Standalone disposable-simulator diagnosis, never a GaleriQ product target.
/// Only the observed Gregorian calendar Cell is selectable. No direction input.
@MainActor
final class CalendarUserSelectionUITests: XCTestCase {
    private func keep(_ name: String, _ application: XCUIApplication) {
        let text = XCTAttachment(data: Data(application.debugDescription.utf8), uniformTypeIdentifier: "public.plain-text")
        text.name = name + "-AX"; text.lifetime = .keepAlways; add(text)
        let image = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        image.name = name; image.lifetime = .keepAlways; add(image)
    }

    private func json(_ name: String, _ value: [String: Any]) throws {
        guard JSONSerialization.isValidJSONObject(value) else { throw CocoaError(.propertyListWriteInvalid) }
        let data = try JSONSerialization.data(withJSONObject: value, options: [.sortedKeys, .prettyPrinted])
        let attachment = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
        attachment.name = name; attachment.lifetime = .keepAlways; add(attachment)
    }

    private func foundation(_ phase: String, captureArguments: Bool) throws {
        let app = XCUIApplication()
        app.launchArguments = captureArguments
            ? ["-qa-probe-mode", "capture-arguments", "-AppleLanguages", "(ar)", "-AppleLocale", "ar_SA"]
            : ["-qa-probe-mode", "no-override"]
        XCTAssertTrue(app.launchEnvironment.isEmpty)
        app.launch()
        let result = app.staticTexts["calendar.probe.result"]
        guard result.waitForExistence(timeout: 30) else {
            keep(phase + "-Foundation-missing", app)
            XCTFail("Actual standalone Foundation result missing")
            return
        }
        let mode = captureArguments ? "capture-arguments" : "no-override"
        keep(phase + "-Foundation-" + mode, app)
        let raw = try XCTUnwrap(result.value as? String)
        let value = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(raw.utf8)) as? [String: Any])
        XCTAssertEqual(value["schema"] as? Int, 1)
        XCTAssertEqual((value["rows"] as? [[String: Any]])?.count, 4)
        try json(phase + "-foundation-" + mode, value)
        app.terminate()
    }

    private func ready(_ element: XCUIElement, timeout: TimeInterval = 20) -> Bool {
        let deadline = Date().addingTimeInterval(timeout)
        repeat {
            if element.exists && element.isHittable { return true }
            Thread.sleep(forTimeInterval: 0.1)
        } while Date() < deadline
        return false
    }

    private func gregorian(_ settings: XCUIApplication, phase: String) throws -> XCUIElement {
        let cells = settings.cells.matching(identifier: "GREGORIAN_CALENDAR")
        guard cells.count == 1, cells.element.label == "الميلادي", ready(cells.element) else {
            keep(phase + "-Settings-invalid-Gregorian-target", settings)
            XCTFail("Exact observed Gregorian label/identity/readiness prerequisite failed; no input")
            throw CocoaError(.featureUnsupported)
        }
        return cells.element
    }

    private func calendarPage(_ phase: String) throws -> XCUIApplication {
        let settings = XCUIApplication(bundleIdentifier: "com.apple.Preferences")
        guard settings.launchArguments.isEmpty && settings.launchEnvironment.isEmpty else {
            keep(phase + "-Settings-overrides-rejected", settings)
            XCTFail("Settings must have no app-specific language/environment overrides")
            throw CocoaError(.featureUnsupported)
        }
        settings.launch()
        guard settings.wait(for: .runningForeground, timeout: 30) else {
            keep(phase + "-Settings-not-foreground", settings)
            XCTFail("Settings is not running foreground; no input")
            throw CocoaError(.featureUnsupported)
        }
        keep(phase + "-Settings-entry-no-override", settings)
        // Every route ID and the target Cell were independently retained in
        // run 47454794267/1 baseline. Resume only from an actually visible page.
        for _ in 0..<4 {
            let pageDeadline = Date().addingTimeInterval(20)
            repeat {
                let known = settings.cells.matching(identifier: "GREGORIAN_CALENDAR").firstMatch
                let routes = ["CALENDAR", "INTERNATIONAL", "com.apple.settings.general"]
                if (known.exists && known.isHittable) || routes.contains(where: {
                    let button = settings.buttons.matching(identifier: $0).firstMatch
                    return button.exists && button.isHittable
                }) { break }
                Thread.sleep(forTimeInterval: 0.1)
            } while Date() < pageDeadline
            let cells = settings.cells.matching(identifier: "GREGORIAN_CALENDAR")
            if cells.count == 1, cells.element.isHittable {
                _ = try gregorian(settings, phase: phase)
                keep(phase + "-Settings-calendar", settings)
                return settings
            }
            let routes = [("CALENDAR", "GREGORIAN_CALENDAR"),
                          ("INTERNATIONAL", "CALENDAR"),
                          ("com.apple.settings.general", "INTERNATIONAL")]
            var advanced = false
            for (identifier, next) in routes {
                let matches = settings.buttons.matching(identifier: identifier)
                guard matches.count == 1, matches.element.isHittable else { continue }
                let target = matches.element
                guard !target.label.isEmpty else { continue }
                keep(phase + "-Settings-before-" + identifier, settings)
                target.tap()
                let nextElement = next == "GREGORIAN_CALENDAR"
                    ? settings.cells.matching(identifier: next).firstMatch
                    : settings.buttons.matching(identifier: next).firstMatch
                guard ready(nextElement) else {
                    keep(phase + "-Settings-route-stopped-" + identifier, settings)
                    XCTFail("Observed Settings route did not reach its exact successor: " + next)
                    throw CocoaError(.featureUnsupported)
                }
                keep(phase + "-Settings-after-" + identifier, settings)
                advanced = true
                break
            }
            if !advanced {
                keep(phase + "-Settings-unknown-route", settings)
                XCTFail("No previously observed Settings route is hittable; do not guess")
                throw CocoaError(.featureUnsupported)
            }
        }
        XCTFail("Bounded observed Settings calendar route exhausted")
        throw CocoaError(.featureUnsupported)
    }

    private func selection(_ phase: String, settings: XCUIApplication, didTap: Bool,
                           selectedBefore: Bool, tapStarted: Double?) throws {
        let targets = settings.cells.matching(identifier: "GREGORIAN_CALENDAR")
        guard targets.count == 1 else {
            keep(phase + "-Settings-selection-missing", settings)
            XCTFail("Exact Gregorian Cell missing after the one supported input")
            throw CocoaError(.featureUnsupported)
        }
        let target = try gregorian(settings, phase: phase)
        keep(phase + "-Settings-selection", settings)
        try json(phase + "-calendar-selection", [
            "schema": 1, "phase": phase, "identifier": target.identifier,
            "label": target.label, "role": "Cell", "hittable": target.isHittable,
            "selectedBefore": selectedBefore, "selectedAfter": target.isSelected,
            "didTap": didTap, "tapStarted": tapStarted.map { $0 as Any } ?? NSNull(),
            "observedAt": Date().timeIntervalSince1970,
            "frame": ["x": target.frame.minX, "y": target.frame.minY,
                      "width": target.frame.width, "height": target.frame.height],
            "settingsArguments": settings.launchArguments,
            "settingsEnvironmentIsEmpty": settings.launchEnvironment.isEmpty])
    }

    func test00FoundationBeforeSelection() throws {
        try foundation("before-selection", captureArguments: false)
        try foundation("before-selection", captureArguments: true)
    }

    func test01SelectGregorianAndObserve() throws {
        let settings = try calendarPage("user-selection")
        let target = try gregorian(settings, phase: "before-one-user-tap")
        let selectedBefore = target.isSelected
        let tapStarted = selectedBefore ? nil : Date().timeIntervalSince1970
        if !selectedBefore {
            target.tap()
            let deadline = Date().addingTimeInterval(20)
            while target.exists && !target.isSelected && Date() < deadline {
                Thread.sleep(forTimeInterval: 0.1)
            }
        }
        // Record selection and effective results even if iOS ignored the tap.
        // A diagnostic test's success is never a Gregorian-setting assertion.
        try selection("after-selection", settings: settings, didTap: !selectedBefore,
                      selectedBefore: selectedBefore, tapStarted: tapStarted)
        settings.terminate()
        try foundation("after-selection", captureArguments: false)
        try foundation("after-selection", captureArguments: true)
    }

    func test02ObserveAfterRebootWithoutSelectionInput() throws {
        let settings = try calendarPage("after-reboot")
        let target = try gregorian(settings, phase: "after-reboot-no-input")
        try selection("after-reboot", settings: settings, didTap: false,
                      selectedBefore: target.isSelected, tapStarted: nil)
        settings.terminate()
        try foundation("after-reboot", captureArguments: false)
        try foundation("after-reboot", captureArguments: true)
    }
}
