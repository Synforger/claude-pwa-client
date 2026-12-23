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
/// 行き先の決め方は `LinkTarget`。 今の画面と違う backend 宛ての物は、 `ServersPlugin` がそこへ移ってから知らせる
/// (= 移る前に知らせると、 別の機械の画面が受けて消える)。 一覧に無い host の Deck の URL は、 その機械の https の頁を
/// 既定のブラウザへ渡す。
@objc(AppLinkPlugin)
public class AppLinkPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "AppLinkPlugin"
    public let jsName = "AppLink"
    public let pluginMethods: [CAPPluginMethod] = []

    override public func load() {
        NotificationCenter.default.addObserver(
            self, selector: #selector(handleOpenURL(_:)), name: .capacitorSceneOpenURL, object: nil)
    }

    @objc private func handleOpenURL(_ notification: Notification) {
        guard let url = notification.userInfo?["url"] as? URL else { return }
        let servers = bridge?.plugin(withName: "Servers") as? ServersPlugin
        switch LinkTarget.of(url, servers: servers?.serverList ?? ServerList([])) {
        case .session(let sid, let call, let server):
            hand("openSession", ["sid": sid, "call": call], to: server, through: servers)
        case .deck(let query, let server):
            hand("openDeck", query, to: server, through: servers)
        case .browser(let page):
            DispatchQueue.main.async { UIApplication.shared.open(page) }
        case nil:
            break
        }
    }

    private func hand(_ event: String, _ data: [String: Any], to server: Int?, through servers: ServersPlugin?) {
        let notify = { [weak self] () -> Void in
            self?.notifyListeners(event, data: data, retainUntilConsumed: true)
        }
        guard let servers else {
            notify()
            return
        }
        servers.deliver(to: server, notify)
    }

    /// そのタブを開いて通話も始める URL (= Siri の「通話」 が自分の app へ開く)
    static func callURL(sid: String) -> URL? {
        var parts = URLComponents()
        parts.scheme = LinkTarget.scheme
        parts.host = "open"
        parts.queryItems = [URLQueryItem(name: "ses", value: sid), URLQueryItem(name: "call", value: "1")]
        return parts.url
    }
}
