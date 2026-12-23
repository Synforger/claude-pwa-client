import WebKit

/// Stands between the web view and Capacitor's navigation delegate, to learn how one load ended: Capacitor tells a
/// failed load to nobody but its log. Every method goes on to Capacitor's delegate. `ServersPlugin` installs it.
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

    /// Call `ended` once, with whether the load `navigation` reached its end.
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

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        target?.webView?(webView, didFinish: navigation)
        end(navigation, success: true)
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        target?.webView?(webView, didFail: navigation, withError: error)
        end(navigation, success: false)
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
