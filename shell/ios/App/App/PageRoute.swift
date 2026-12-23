import Foundation

/// Where a page the screen opens goes (no state, no screen): inside the app, in the in-app browser sheet, or in the
/// default browser. `screens` = the addresses that count as the app's own screen now: the server shown, and the one
/// being loaded while the app moves. The other listed servers are outside like any web page. `PageSheetPlugin` asks.
enum PageRoute {
    /// Is this the screen's own backend (host and port)? With no known screen, nothing is.
    static func isScreen(_ url: URL, screens: [URL]) -> Bool {
        screens.contains { url.host?.lowercased() == $0.host?.lowercased() && url.port == $0.port }
    }

    /// Would the main frame lose the app's screen by going there (another host, or the backend's file door)?
    static func leavesApp(_ url: URL, screens: [URL]) -> Bool {
        !screens.isEmpty && (!isScreen(url, screens: screens) || url.path.hasPrefix("/file/"))
    }

    /// Web pages outside the backend and `/file/open?path=<….html | ….htm>` (the window the screen opens for a tapped
    /// HTML file) go to the default browser.
    static func opensInDefaultBrowser(_ url: URL, screens: [URL]) -> Bool {
        if !isScreen(url, screens: screens) {
            return true
        }
        guard url.path.hasSuffix("/file/open"),
              let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems,
              let path = items.first(where: { $0.name == "path" })?.value?.lowercased()
        else {
            return false
        }
        return path.hasSuffix(".html") || path.hasSuffix(".htm")
    }
}
