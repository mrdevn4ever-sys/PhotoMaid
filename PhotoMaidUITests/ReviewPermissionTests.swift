import UIKit
import XCTest

/// App Review 01.12.2026 (5.1.1(iv)): stellt den Weg des Prüfers nach – frische Installation, Einführung,
/// iOS-Fotodialog ablehnen, Tracking-Abfrage, Heute/Mediathek ohne Zugriff, Zugriff zurückgesetzt, erneut fragen.
/// Läuft nur über `ci.yml` mit `review_check` (iPad Air 11" M3 im iPhone-Modus und iPhone 17).
/// Kein Kauf, kein Löschen; Debug-Build mit Googles Test-Werbung.
/// Antwort für XCTests Unterbrechungs-Handler (iOS 26 zeigt Systemdialoge nicht immer im Springboard-Baum).
private final class PromptAnswer: @unchecked Sendable {
    var labels: [String] = []
    var answered = false
    var shot: XCUIScreenshot?
}

@MainActor
final class ReviewPermissionTests: XCTestCase {
    private var app: XCUIApplication!
    private var language = "en"
    private var localized: Bundle!
    private var step = 0
    private var findings: [String] = []
    private var googleMessageSeen = false
    private let prompt = PromptAnswer()
    private var springboard: XCUIApplication { XCUIApplication(bundleIdentifier: "com.apple.springboard") }

    private let denyLabels = ["Don’t Allow", "Don't Allow", "Nicht erlauben"]
    private let fullAccessLabels = ["Allow Full Access", "Vollen Zugriff erlauben", "Allow Access to All Photos",
                                    "Zugriff auf alle Fotos erlauben"]
    private let trackingDenyLabels = ["Ask App Not to Track", "App-Tracking ablehnen",
                                      "App bitten, kein Tracking durchzuführen"]

    override func setUp() async throws {
        guard ProcessInfo.processInfo.environment["PM_REVIEW_CHECK"] == "1" else {
            throw XCTSkip("Only run through ci.yml review_check")
        }
        language = ProcessInfo.processInfo.environment["PM_REVIEW_LANG"] ?? "en"
        let resources = Bundle(for: Self.self)
        localized = try XCTUnwrap(Bundle(path: resources.bundlePath + "/\(language).lproj"),
                                  "Missing \(language).lproj in the UI test bundle")
        // Alle Prüfpunkte sammeln, auch wenn einer fehlschlägt – der Bericht soll vollständig sein.
        continueAfterFailure = true
        let box = prompt
        addUIInterruptionMonitor(withDescription: "Review: answer only the expected system prompt") { alert in
            let predicate = NSPredicate(format: "label IN %@", box.labels as NSArray)
            guard !box.labels.isEmpty,
                  let button = alert.descendants(matching: .any).matching(predicate)
                    .allElementsBoundByIndex.first(where: { $0.exists && $0.isHittable }) else { return false }
            box.shot = XCUIScreen.main.screenshot()
            button.tap()
            box.answered = true
            return true
        }
        app = XCUIApplication()
        app.launchArguments = ["-AppleLanguages", "(\(language))",
                               "-AppleLocale", language == "de" ? "de_DE" : "en_US"]
    }

    override func tearDown() async throws {
        app?.terminate()
        guard let dir = ProcessInfo.processInfo.environment["SCREENSHOT_DIR"], !dir.isEmpty else { return }
        let url = URL(fileURLWithPath: dir, isDirectory: true)
        try? FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        try? (findings.joined(separator: "\n") + "\n").write(to: url.appendingPathComponent("review-findings.txt"),
                                                            atomically: true, encoding: .utf8)
    }

    // MARK: - Helfer

    private func t(_ key: String) -> String { localized.localizedString(forKey: key, value: key, table: nil) }
    private func pause(_ seconds: Double = 0.8) { Thread.sleep(forTimeInterval: seconds) }

    private func snap(_ name: String, of target: XCUIApplication? = nil) {
        step += 1
        let file = String(format: "review_%02d_%@", step, name)
        let shown = target ?? app!
        checkpoint(file, app: shown)
        if let dir = ProcessInfo.processInfo.environment["SCREENSHOT_DIR"], !dir.isEmpty {
            let url = URL(fileURLWithPath: dir, isDirectory: true).appendingPathComponent(file + ".txt")
            try? shown.debugDescription.write(to: url, atomically: true, encoding: .utf8)
        }
    }

    /// Lange Texte (Sätze mit Satzzeichen) nicht als Kennung abfragen – XCTest lehnt solche Abfragen teils ab.
    private func text(_ value: String) -> XCUIElement {
        app.staticTexts.matching(NSPredicate(format: "label == %@", value)).firstMatch
    }
    private func button(_ value: String) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label == %@", value)).firstMatch
    }

    private func note(_ text: String) {
        findings.append(text)
        let attachment = XCTAttachment(string: text)
        attachment.name = "finding"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    /// iOS 26 zeigt den Fotodialog nicht immer als XCUI-Alert – daher über alle Springboard-Elemente suchen.
    private func systemButton(_ labels: [String], timeout: TimeInterval) -> XCUIElement? {
        let predicate = NSPredicate(format: "label IN %@", labels as NSArray)
        let deadline = Date().addingTimeInterval(timeout)
        repeat {
            let matches = springboard.descendants(matching: .any).matching(predicate).allElementsBoundByAccessibilityElement
            if let hit = matches.first(where: { $0.exists && $0.isHittable }) { return hit }
            pause(0.5)
        } while Date() < deadline
        return nil
    }

    /// Systemdialog beantworten: direkt im Springboard-Baum oder – falls iOS ihn dort nicht zeigt – über den
    /// Unterbrechungs-Handler, den ein Tipp in die Statusleiste auslöst. Nur die erwarteten Knöpfe werden gedrückt.
    private func answerSystemPrompt(_ labels: [String], name: String, timeout: TimeInterval) -> Bool {
        prompt.labels = labels
        prompt.answered = false
        prompt.shot = nil
        defer { prompt.labels = [] }
        let deadline = Date().addingTimeInterval(timeout)
        repeat {
            if let button = systemButton(labels, timeout: 1) {
                snap(name, of: springboard)
                button.tap()
                pause(1.5)
                return true
            }
            app.coordinate(withNormalizedOffset: CGVector(dx: 0.98, dy: 0.02)).tap()
            if prompt.answered {
                step += 1
                let file = String(format: "review_%02d_%@", step, name)
                if let shot = prompt.shot {
                    let attachment = XCTAttachment(screenshot: shot)
                    attachment.name = file
                    attachment.lifetime = .keepAlways
                    add(attachment)
                    if let dir = ProcessInfo.processInfo.environment["SCREENSHOT_DIR"], !dir.isEmpty {
                        try? shot.pngRepresentation.write(to: URL(fileURLWithPath: dir).appendingPathComponent(file + ".png"))
                    }
                }
                note("\(name): answered via interruption monitor")
                pause(1.5)
                return true
            }
            pause(0.5)
        } while Date() < deadline
        return false
    }

    /// Kein Knopf darf zum Erlauben drängen (Guideline 5.1.1(iv)).
    private func assertNoAllowButton(_ context: String) {
        let words = language == "de" ? ["erlauben", "zulassen", "aktivieren"] : ["allow", "enable access", "grant"]
        for word in words {
            let hits = app.buttons.matching(NSPredicate(format: "label CONTAINS[c] %@", word))
                .allElementsBoundByIndex.filter(\.exists).map(\.label)
            if !hits.isEmpty { note("FAIL \(context): button mentions '\(word)': \(hits)") }
            XCTAssertTrue(hits.isEmpty, "\(context): button mentions '\(word)': \(hits)")
        }
    }

    private func skipTourIfShown() {
        let skip = app.buttons[t("tour_skip")].firstMatch
        if skip.waitForExistence(timeout: 2), skip.isHittable { skip.tap(); pause() }
    }

    /// Googles Mitteilung (Einwilligung oder IDFA-Erläuterung) vor der Tracking-Abfrage. Web-Inhalt von UMP; im
    /// AX-Baum hängen ihre Texte teils direkt an der App. Text als Beleg sichern, dann mit „Continue“ bzw. Zustimmung
    /// weiter. Ihr Inhalt wird in AdMob gepflegt (Debug-Builds: Googles Beispielmitteilung), nicht in der App.
    private func googleMessageFrame() -> CGRect? {
        let known = app.staticTexts["Our app wants to stay free for you"]
        if known.exists {
            let web = app.webViews.allElementsBoundByIndex.first { $0.exists && $0.frame.contains(known.frame) }
            return web?.frame ?? app.frame
        }
        return app.webViews.allElementsBoundByIndex
            .first { $0.exists && $0.isHittable && $0.frame.height > app.frame.height * 0.3 }?.frame
    }

    private func handleGoogleMessage() -> Bool {
        guard let area = googleMessageFrame() else { return false }
        if !googleMessageSeen {
            googleMessageSeen = true
            let texts = app.staticTexts.allElementsBoundByIndex
                .filter { $0.exists && area.intersects($0.frame) }.map(\.label).filter { !$0.isEmpty }.prefix(20)
            note("INFO Google message before ATT (configured in AdMob): \(Array(texts))")
            snap("google_message_before_tracking")
        }
        let labels = ["Continue", "Weiter", "Consent", "I consent", "Agree", "Zustimmen", "Einwilligen"]
        let next = app.descendants(matching: .any).matching(NSPredicate(format: "label IN %@", labels as NSArray))
            .allElementsBoundByIndex.first { $0.exists && $0.isHittable && area.intersects($0.frame) }
        next?.tap()
        pause(1.2)
        return next != nil
    }

    /// Bis zu `timeout` Sekunden: Google-Mitteilung weg, Tracking-Abfrage beantwortet. Gibt zurück, ob ATT kam.
    private func resolveTracking(timeout: TimeInterval) -> Bool {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            _ = handleGoogleMessage()
            if answerSystemPrompt(trackingDenyLabels, name: "system_tracking_prompt", timeout: 2) { return true }
        }
        return false
    }

    // MARK: - Ablauf des Prüfers

    func test10ReviewerPermissionFlow() throws {
        note("device=\(UIDevice.current.model) idiom=\(UIDevice.current.userInterfaceIdiom.rawValue) language=\(language)")
        app.launch()

        // 1. Einführung: der letzte Knopf vor dem iOS-Fotodialog heißt neutral „Next/Weiter“.
        let next = app.buttons["onboarding.next"]
        XCTAssertTrue(next.waitForExistence(timeout: 40), "Introduction must appear on a fresh install")
        for page in 1...5 {
            XCTAssertTrue(next.waitForExistence(timeout: 10), "Intro page \(page)")
            if page == 5 {
                XCTAssertEqual(next.label, t("onb_next"), "Last intro button before the system prompt")
                note("intro page 5 button: '\(next.label)' (expected '\(t("onb_next"))')")
                assertNoAllowButton("intro_page_5")
            }
            snap("intro_page_\(page)")
            next.tap()
            pause()
        }

        // 2. iOS-Fotodialog erscheint direkt danach – ablehnen wie ein vorsichtiger Nutzer.
        guard answerSystemPrompt(denyLabels, name: "system_photos_prompt", timeout: 30) else {
            snap("photos_prompt_missing", of: springboard)
            XCTFail("The iOS Photos prompt must follow the last intro page")
            return
        }

        // 3. Free-Version: ggf. Googles Mitteilung, dann die iOS-Tracking-Abfrage ohne eigenen App-Hinweis davor.
        let trackingShown = resolveTracking(timeout: 45)
        note("tracking prompt shown: \(trackingShown)")
        XCTAssertTrue(trackingShown, "Free version must ask via App Tracking Transparency (tracking is declared)")
        XCTAssertNil(googleMessageFrame(), "Google message must be closed before checking the app")
        pause(2)
        skipTourIfShown()

        // 4. Heute ohne Zugriff: Hinweis + „Zugriff ändern“, kein „Erlauben“-Knopf.
        let deniedTitle = text(t("today_access_denied_title"))
        XCTAssertTrue(deniedTitle.waitForExistence(timeout: 20), "Today must explain the missing access")
        XCTAssertTrue(button(t("today_limited_action")).exists, "Today must offer '\(t("today_limited_action"))'")
        assertNoAllowButton("today_denied")
        snap("today_denied")

        // 5. Mediathek ohne Zugriff: „iOS-Einstellungen öffnen“ öffnet tatsächlich die Einstellungen.
        app.pmTab("Fotos").tap()
        let openSettings = button(t("privacy_open_settings"))
        XCTAssertTrue(openSettings.waitForExistence(timeout: 10), "Library must offer '\(t("privacy_open_settings"))'")
        assertNoAllowButton("library_denied")
        snap("library_denied")
        if openSettings.exists {
            openSettings.tap()
            let settings = XCUIApplication(bundleIdentifier: "com.apple.Preferences")
            let opened = settings.wait(for: .runningForeground, timeout: 10)
            note("library 'open settings' opened iOS Settings: \(opened)")
            XCTAssertTrue(opened, "The Settings button must open iOS Settings")
            snap("ios_settings_opened", of: settings)
            app.activate()
            pause()
        }

        // 6. Zugriff zurückgesetzt (wie nach einem Update oder Zurücksetzen der Datenschutzeinstellungen):
        //    Heute und Mediathek erklären neutral und bieten „Fortfahren“.
        app.terminate()
        app.resetAuthorizationStatus(for: .photos)
        app.launch()
        pause(2)
        if resolveTracking(timeout: 8) { note("WARN tracking prompt appeared again after relaunch") }
        skipTourIfShown()
        let continueToday = button(t("vault2_continue"))
        XCTAssertTrue(continueToday.waitForExistence(timeout: 20), "Today must offer '\(t("vault2_continue"))'")
        XCTAssertTrue(text(t("onb_access_text")).exists, "Today must explain the access neutrally")
        assertNoAllowButton("today_not_determined")
        snap("today_not_determined")

        app.pmTab("Fotos").tap()
        XCTAssertTrue(button(t("vault2_continue")).waitForExistence(timeout: 10),
                      "Library must offer '\(t("vault2_continue"))'")
        assertNoAllowButton("library_not_determined")
        snap("library_not_determined")

        // 7. „Fortfahren“ → iOS-Fotodialog → voller Zugriff → Heute ohne Zugriffskarte.
        app.pmTab("Heute").tap()
        XCTAssertTrue(continueToday.waitForExistence(timeout: 10))
        continueToday.tap()
        guard answerSystemPrompt(fullAccessLabels, name: "system_photos_prompt_again", timeout: 30) else {
            snap("photos_prompt_again_missing", of: springboard)
            XCTFail("'\(t("vault2_continue"))' must lead to the iOS Photos prompt")
            return
        }
        pause(1)
        XCTAssertFalse(button(t("vault2_continue")).exists, "Access card must disappear with full access")
        snap("today_full_access")
        note("flow completed")
    }
}
