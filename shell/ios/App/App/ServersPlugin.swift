import Capacitor
import UIKit
import WebKit

/// The backends the app can show, and the move from one to another inside the same web view (so the plugins, and a
/// call of `BackgroundVoicePlugin`, stay). It holds the one truth of which server the screen is on and where it is
/// moving to: Capacitor's `config.serverURL` stays the one of the start. What to do on each event is decided by
/// `ServerMoves`; this file does it.
///
/// What the screen calls:
///   list()          { servers: [{ name, url }], current: <index> }
///   open({ index }) asks the server (`/healthz`, 8 s, only 200) and loads its screen; rejects with the code
///                   `unreachable` (the screen shown is left as it is) or `busy` (a move is running)
///   stay()          the answer "no" to `leave`: the waiting link is dropped
/// Events to the screen (not kept for a screen that does not listen yet):
///   leave { index }  a link is for that server: ask what would be lost, then `open` it or `stay`
///   leave {}         no link waits any more: take the question back
///
/// The server last shown is remembered and started from the next time. The widgets, Siri, the screen broadcast, the
/// device link and the app's log stay with the primary server (`ServerAddress`).
@objc(ServersPlugin)
public class ServersPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "ServersPlugin"
    public let jsName = "Servers"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "list", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "open", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "stay", returnType: CAPPluginReturnPromise),
    ]

    private static let rememberedKey = "servers.last"
    private static let answerWithin: TimeInterval = 8

    private let servers = ServersPlugin.configured()
    private lazy var moves = ServerMoves<() -> Void>(
        count: servers.servers.count,
        current: servers.startIndex(remembered: UserDefaults.standard.string(forKey: Self.rememberedKey)))
    private var watch: NavigationWatch?
    private var screenCall: CAPPluginCall?
    private var appearance: NSObjectProtocol?

    private static func configured() -> ServerList {
        guard let file = Bundle.main.url(forResource: "capacitor.config", withExtension: "json"),
              let data = try? Data(contentsOf: file),
              let config = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return ServerList([]) }
        return ServerList(config: config)
    }

    /// The address the app starts from (nil when the build names none).
    var startURL: URL? {
        servers.servers.isEmpty ? nil : servers.servers[moves.current].url
    }

    /// The addresses that count as the app's own screen now.
    var screenURLs: [URL] {
        guard !servers.servers.isEmpty else { return [] }
        return ([moves.current] + [moves.destination].compactMap { $0 }).map { servers.servers[$0].url }
    }

    var serverList: ServerList { servers }

    /// Can the screen shown be asked to leave? (Capacitor drops every listener when a load starts.)
    private var screenListens: Bool { hasListeners("leave") }

    /// Watch the loads of the screen. Call once the web view exists.
    func watchScreen(_ webView: WKWebView) {
        watch = NavigationWatch(over: webView)
    }

    /// Hand a link over on the screen of the server `to` (nil = the screen shown), moving there first when needed.
    func deliver(to: Int?, _ link: @escaping () -> Void) {
        DispatchQueue.main.async {
            self.run(self.moves.link(to: to, link, screenListens: self.screenListens))
        }
    }

    override public func load() {
        // beside the first load: does the server the app started from answer?
        appearance = NotificationCenter.default.addObserver(
            forName: .capacitorViewDidAppear, object: nil, queue: .main) { [weak self] _ in
            guard let self, let appearance = self.appearance else { return }
            NotificationCenter.default.removeObserver(appearance)
            self.appearance = nil
            let index = self.moves.current
            guard self.servers.servers.count > 1 else { return }
            self.ask(index) { reachable in self.run(self.moves.startProbed(index, reachable: reachable)) }
        }
    }

    @objc func list(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            call.resolve([
                "servers": self.servers.servers.map { ["name": $0.name, "url": $0.url.absoluteString] },
                "current": self.moves.current,
            ])
        }
    }

    @objc func open(_ call: CAPPluginCall) {
        guard let index = call.getInt("index") else {
            call.reject("index is required")
            return
        }
        DispatchQueue.main.async {
            guard let actions = self.moves.open(index) else {
                call.reject("another move is running", "busy")
                return
            }
            self.screenCall = call
            self.run(actions)
        }
    }

    @objc func stay(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            self.moves.stay()
            call.resolve()
        }
    }

    private func run(_ actions: [ServerMoves<() -> Void>.Action]) {
        for action in actions {
            switch action {
            case .probe(let index):
                ask(index) { [weak self] reachable in
                    guard let self else { return }
                    self.run(self.moves.probed(reachable: reachable, screenListens: self.screenListens))
                }
            case .load(let index):
                show(index)
            case .remember(let index):
                UserDefaults.standard.set(servers.servers[index].url.absoluteString, forKey: Self.rememberedKey)
            case .deliver(let link):
                link()
            case .answerScreen(let reachable):
                if reachable {
                    screenCall?.resolve()
                } else {
                    screenCall?.reject("the server does not answer", "unreachable")
                }
                screenCall = nil
            case .unreachable(let index):
                tell(unreachable: index, choices: [])
            case .askScreen(let index):
                notifyListeners("leave", data: index.map { ["index": $0] } ?? [:])
            case .ask(let failed):
                tell(unreachable: failed, choices: [failed] + servers.servers.indices.filter { $0 != failed })
            }
        }
    }

    /// Does the server answer? `done` runs on the main queue.
    private func ask(_ index: Int, done: @escaping (Bool) -> Void) {
        guard let url = ServerList.healthURL(of: servers.servers[index]) else {
            DispatchQueue.main.async { done(false) }
            return
        }
        let settings = URLSessionConfiguration.ephemeral
        settings.timeoutIntervalForRequest = Self.answerWithin
        settings.timeoutIntervalForResource = Self.answerWithin
        let session = URLSession(configuration: settings)
        session.dataTask(with: url) { _, response, _ in
            let reachable = ServerList.isAnswer(status: (response as? HTTPURLResponse)?.statusCode)
            DispatchQueue.main.async { done(reachable) }
        }.resume()
        session.finishTasksAndInvalidate()
    }

    private func show(_ index: Int) {
        let url = servers.servers[index].url
        CAPLog.print("[Servers] loading the screen of server \(index)")
        guard let webView = bridge?.webView, let watch, let navigation = webView.load(URLRequest(url: url)) else {
            run(moves.loaded(success: false))
            return
        }
        watch.expect(navigation) { [weak self] success in
            guard let self else { return }
            CAPLog.print("[Servers] the page of server \(index) \(success ? "arrived" : "failed to load")")
            self.run(self.moves.loaded(success: success))
        }
    }

    /// "<name> cannot be reached", with a button for each of `choices` (the first one = try again); none = only closed.
    private func tell(unreachable index: Int, choices: [Int]) {
        let japanese = Locale.preferredLanguages.first?.hasPrefix("ja") == true
        let name = servers.servers[index].name
        let alert = UIAlertController(
            title: japanese ? "\(name) につながりません" : "Cannot reach \(name)", message: nil, preferredStyle: .alert)
        for choice in choices {
            let other = servers.servers[choice].name
            let title: String
            if choice == index {
                title = japanese ? "もう一度" : "Try again"
            } else {
                title = japanese ? "\(other) を開く" : "Open \(other)"
            }
            alert.addAction(UIAlertAction(title: title, style: .default) { [weak self] _ in
                guard let self else { return }
                self.run(self.moves.choose(choice))
            })
        }
        if choices.isEmpty {
            alert.addAction(UIAlertAction(title: "OK", style: .cancel))
        }
        guard var top = bridge?.viewController else { return }
        while let shown = top.presentedViewController {
            top = shown
        }
        top.present(alert, animated: true)
    }
}
