import WebKit

// NavigationWatch between a real web view and a delegate like Capacitor's: every method still reaches the delegate,
// and whether the page of the awaited load arrived is told once. The web view is never put in a window.

private final class Delegate: NSObject, WKNavigationDelegate {
    var seen: [String] = []

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void) {
        seen.append("decide")
        decisionHandler(action.request.url?.host == "cancelled.invalid" ? .cancel : .allow)
    }

    func webView(_ webView: WKWebView, didStartProvisionalNavigation navigation: WKNavigation!) { seen.append("start") }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) { seen.append("finish") }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        seen.append("fail")
    }
}

/// Run the main run loop until `done` or some seconds pass.
private func wait(until done: () -> Bool) {
    let end = Date(timeIntervalSinceNow: 20)
    while !done() && Date() < end {
        RunLoop.main.run(mode: .default, before: Date(timeIntervalSinceNow: 0.05))
    }
}

func testNavigationWatch() {
    let webView = WKWebView()
    expect(NavigationWatch(over: webView) == nil, true, "a web view with no delegate is not watched")

    let delegate = Delegate()
    webView.navigationDelegate = delegate
    guard let watch = NavigationWatch(over: webView) else {
        expect(false, true, "the watch is installed")
        return
    }

    var ends: [Bool] = []
    var finishedWhenTold = true
    let shown = webView.loadHTMLString("<p>a</p>", baseURL: nil)!
    watch.expect(shown) {
        ends.append($0)
        finishedWhenTold = delegate.seen.contains("finish")
    }
    wait { delegate.seen.contains("finish") }
    expect(ends, [true], "a load whose page arrives is told as a success, once")
    expect(finishedWhenTold, false, "and told when the page arrives, not when it has finished")
    expect(delegate.seen, ["decide", "start", "finish"], "the delegate behind still decides and hears it")

    // the page loads itself again as soon as it has arrived (a new build)
    ends = []
    delegate.seen = []
    let arriving = webView.loadHTMLString("<p>c</p>", baseURL: nil)!
    watch.expect(arriving) {
        ends.append($0)
        webView.stopLoading()
        _ = webView.load(URLRequest(url: URL(string: "http://127.0.0.1:18899/")!))
    }
    wait { delegate.seen.contains("fail") }
    expect(delegate.seen.contains("fail"), true, "what was loaded after the arrival did fail")
    expect(ends, [true], "and that is not told as a failure of the awaited load")

    ends = []
    delegate.seen = []
    // nothing listens on this port (not one of the ports WebKit refuses by itself, which end differently)
    let refused = webView.load(URLRequest(url: URL(string: "http://127.0.0.1:18899/")!))!
    watch.expect(refused) { ends.append($0) }
    wait { !ends.isEmpty }
    expect(ends, [false], "a load that fails is told as a failure")
    expect(delegate.seen.last, "fail", "and the delegate behind hears it")

    ends = []
    delegate.seen = []
    _ = webView.load(URLRequest(url: URL(string: "http://127.0.0.1:18899/")!))
    let second = webView.loadHTMLString("<p>b</p>", baseURL: nil)!
    watch.expect(second) { ends.append($0) }
    // to its end, so nothing of this load is heard by the next case
    wait { delegate.seen.contains("finish") }
    expect(ends, [true], "the end of a load that was replaced is not taken for the awaited one")

    ends = []
    delegate.seen = []
    _ = webView.load(URLRequest(url: URL(string: "http://cancelled.invalid/")!))
    wait { delegate.seen.contains("decide") }
    expect(delegate.seen, ["decide"], "the delegate behind can still cancel a navigation")
}
