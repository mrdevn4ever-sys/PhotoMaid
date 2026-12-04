import XCTest

/// Read-only system UI probe. No GaleriQ launch, test locale or Settings overrides.
@MainActor
final class SystemLanguageUITests: XCTestCase {
    private func keep(_ name: String, text: String) {
        let evidence = XCTAttachment(data: Data(text.utf8), uniformTypeIdentifier: "public.plain-text")
        evidence.name = name
        evidence.lifetime = .keepAlways
        add(evidence)
        print("BEGIN_\(name)\n\(text)\nEND_\(name)")
    }

    private func keepScreen(_ name: String) {
        let screenshot = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        screenshot.name = name
        screenshot.lifetime = .keepAlways
        add(screenshot)
    }

    func testSystemUIWithoutApplicationOrSettingsLanguageOverrides() {
        let springBoard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        keep("SpringBoard-before-Settings-AX", text: springBoard.debugDescription)
        keepScreen("SpringBoard-before-Settings")

        let settings = XCUIApplication(bundleIdentifier: "com.apple.Preferences")
        XCTAssertTrue(settings.launchArguments.isEmpty, "No Settings launch override is allowed")
        XCTAssertTrue(settings.launchEnvironment.isEmpty, "No Settings launch environment override is allowed")
        settings.launch()
        XCTAssertTrue(settings.wait(for: .runningForeground, timeout: 30))
        keep("Settings-no-override-AX", text: settings.debugDescription)
        keepScreen("Settings-no-override")
        keep("SpringBoard-after-Settings-AX", text: springBoard.debugDescription)
        print("SYSTEM_LANGUAGE_DIAGNOSTIC_COMPLETE")
    }
}
