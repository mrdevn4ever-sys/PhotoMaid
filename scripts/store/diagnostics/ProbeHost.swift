import SwiftUI

// Disposable XCTest host only. The UI test never launches this application.
@main
struct SystemLanguageProbeHost: App {
    var body: some Scene {
        WindowGroup { Text("System language diagnostic host") }
    }
}
