import WebKit

/// Stands between the web view and Capacitor's navigation delegate, to learn whether one load brought its page:
/// Capacitor tells a failed load to nobody but its log. Every method goes on to Capacitor's delegate. `ServersPlugin`
/// installs it.
///
/// Success is told when the page arrives (`didCommit`), before its scripts run. What happens to it afterwards (the page
/// loading itself again for a new build, a failure while the rest of it comes) says nothing about the move.
final class NavigationWatch: NSObject, WKNavigationDelegate {
    private weak var target: (NSObject & WKNavigationDelegate)?
    private var awaited: WKNavigation?
    private var ended: ((Bool) -> Void)?

    /// nil when the web view has no delegate to pass on to.
    init?(over webView: WKWebView) {
        guard let target = webView.navigationDelegate as? (NSObject & WKNavigationDelegate) else { return nil }
        self.target = target
        super.init()
        // set last: the web view asks which methods the delegate has when it is set
        webView.navigationDelegate = self
    }

    /// Call `ended` once, with whether the page of the load `navigation` arrived.
    func expect(_ navigation: WKNavigation, ended: @escaping (Bool) -> Void) {
        awaited = navigation
        self.ended = ended
    }

    override func responds(to selector: Selector!) -> Bool {
        super.responds(to: selector) || target?.responds(to: selector) == true
    }

    override func forwardingTarget(for selector: Selector!) -> Any? {
        target
    }

    func webView(_ webView: WKWebView, didCommit navigation: WKNavigation!) {
        target?.webView?(webView, didCommit: navigation)
        end(navigation, success: true)
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        target?.webView?(webView, didFailProvisionalNavigation: navigation, withError: error)
        end(navigation, success: false)
    }

    private func end(_ navigation: WKNavigation?, success: Bool) {
        guard let awaited, navigation === awaited, let ended else { return }
        self.awaited = nil
        self.ended = nil
        ended(success)
    }
}
