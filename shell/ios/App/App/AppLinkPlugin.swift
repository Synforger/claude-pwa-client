import Capacitor
import Foundation
import UIKit

/// app を開く URL (= `claudepwa://open?ses=<sid>`、 通話も始めるなら `&call=1`。 Deck の行・会話なら
/// `claudepwa://open?deck=<item|talk>&book=..&host=<行き先の機械の host>`) を受けて、 開く所を画面へ渡す plugin。
///
/// URL を出すのはホーム画面のウィジェット (= `Widgets/TabsWidget.swift`) と、 Siri の「通話」 (= `Intents/AskAgent.swift`
/// の `CallAgentIntent`)、 ブラウザや PWA で押された Deck のリンク (= `frontend/src/_common/appLink.js`)。 画面の受け手は
/// `frontend/src/features/session-drawer/appLinks.js`。 URL の型は `Info.plist` の `CFBundleURLTypes` が登録する。
///
/// app が閉じていた時は、 画面の読み込みより先に URL が届く (= Capacitor は plugin が載った後の最初の
/// `capacitorViewDidAppear` で配る)。 受け手がまだ居ない知らせは、 画面が受け手を付けるまで取っておく
/// (= `retainUntilConsumed`)。
///
/// 画面へ知らせる event:
///   openSession { sid, call }   そのタブを開く (= call が true なら、 声とマイクの会話も始める)
///   openDeck { deck, book, id, ... }   Deck の行や会話を開く (= 中身は URL の query から host を除いた全部。 値は文字列)
///
/// Deck の URL の `host` が app の殻の機械 (= `ServerAddress` の host) と違う時は、 その機械の https の頁を既定の
/// ブラウザへ渡す (= app が描けるのは殻の機械の画面だけ)。
@objc(AppLinkPlugin)
public class AppLinkPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "AppLinkPlugin"
    public let jsName = "AppLink"
    public let pluginMethods: [CAPPluginMethod] = []

    static let scheme = "claudepwa"

    override public func load() {
        NotificationCenter.default.addObserver(
            self, selector: #selector(handleOpenURL(_:)), name: .capacitorSceneOpenURL, object: nil)
    }

    @objc private func handleOpenURL(_ notification: Notification) {
        guard let url = notification.userInfo?["url"] as? URL else { return }
        if let sid = Self.sessionId(in: url) {
            let call = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?
                .contains { $0.name == "call" && $0.value == "1" } == true
            notifyListeners("openSession", data: ["sid": sid, "call": call], retainUntilConsumed: true)
            return
        }
        let shell = ServerAddress.base().flatMap(Self.authority(of:))
        switch Self.deckTarget(in: url, shellAuthority: shell) {
        case .screen(let query):
            notifyListeners("openDeck", data: query, retainUntilConsumed: true)
        case .browser(let page):
            DispatchQueue.main.async { UIApplication.shared.open(page) }
        case nil:
            break
        }
    }

    /// そのタブを開いて通話も始める URL (= Siri の「通話」 が自分の app へ開く)
    static func callURL(sid: String) -> URL? {
        var parts = URLComponents()
        parts.scheme = scheme
        parts.host = "open"
        parts.queryItems = [URLQueryItem(name: "ses", value: sid), URLQueryItem(name: "call", value: "1")]
        return parts.url
    }

    /// `claudepwa://open?ses=<sid>` のタブ。 型か形が違う URL は nil (= 他の経路の URL には触らない)。
    static func sessionId(in url: URL) -> String? {
        guard url.scheme == scheme, url.host == "open",
              let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems,
              let sid = items.first(where: { $0.name == "ses" })?.value, !sid.isEmpty else { return nil }
        return sid
    }

    /// Deck のリンクの行き先。 殻の機械の画面で開くか、 別の機械の頁を既定のブラウザで開くか。
    enum DeckTarget: Equatable {
        case screen([String: String])
        case browser(URL)
    }

    /// `claudepwa://open?deck=<種類>&...&host=<機械の host>` の行き先。 型か形が違う URL・`deck` の無い URL は nil (= 他の経路の URL には触らない)。 `host` が無いか殻の機械と同じなら画面 (= 中身は host を除いた
    /// query の全部。 同じ名前が 2 つあれば先の方)、 違えば `https://<host>/?<host を除いた query>`。 殻の機械が分からない
    /// 時 (= `shellAuthority` が nil) は、 殻で開けると言えないのでブラウザへ渡す。 host が機械の名前の形でなければ nil。
    static func deckTarget(in url: URL, shellAuthority: String?) -> DeckTarget? {
        guard url.scheme == scheme, url.host == "open",
              let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems,
              let deck = items.first(where: { $0.name == "deck" })?.value, !deck.isEmpty else { return nil }
        let rest = items.filter { $0.name != "host" }
        let rawHost = items.first(where: { $0.name == "host" })?.value ?? ""
        if rawHost.isEmpty {
            return .screen(queryDictionary(rest))
        }
        guard let machine = URL(string: "https://\(rawHost)"), machine.path.isEmpty, machine.query == nil,
              machine.fragment == nil, machine.user == nil, let authority = authority(of: machine) else { return nil }
        if authority == shellAuthority { return .screen(queryDictionary(rest)) }
        var page = URLComponents()
        page.scheme = "https"
        page.host = machine.host
        page.port = machine.port
        page.path = "/"
        // `+` と区切りの記号も符号にする (= queryItems に任せると `+` が素のまま残り、 行き先の画面が空白と読む)
        page.percentEncodedQuery = rest.map { "\(Self.encoded($0.name))=\(Self.encoded($0.value ?? ""))" }.joined(separator: "&")
        return page.url.map { .browser($0) }
    }

    private static let queryValueAllowed = CharacterSet.urlQueryAllowed.subtracting(CharacterSet(charactersIn: "+&=#"))

    private static func encoded(_ text: String) -> String {
        text.addingPercentEncoding(withAllowedCharacters: queryValueAllowed) ?? ""
    }

    /// 機械の見分け (= 小文字の host と、 その scheme の既定でない port。 `name.ts.net` と `name.ts.net:8443`)。
    static func authority(of url: URL) -> String? {
        guard let host = url.host?.lowercased(), !host.isEmpty else { return nil }
        let defaultPort = url.scheme?.lowercased() == "https" ? 443 : 80
        guard let port = url.port, port != defaultPort else { return host }
        return "\(host):\(port)"
    }

    private static func queryDictionary(_ items: [URLQueryItem]) -> [String: String] {
        var query: [String: String] = [:]
        for item in items where query[item.name] == nil { query[item.name] = item.value ?? "" }
        return query
    }
}
