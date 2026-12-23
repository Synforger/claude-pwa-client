import Capacitor
import SafariServices
import UIKit
import WebKit

/// 画面が開く新しい窓と app の外への遷移を、 会話の画面に戻れる形で開く plugin (= web と HTML のページは OS の既定の
/// ブラウザ、 それ以外は app の中の閲覧の画面 `SFSafariViewController`。 上の「完了」 で閉じて元の画面に戻る)。
///
/// Capacitor の既定では、 新しい窓 (= `window.open(…, '_blank')`・`<a target="_blank">`) と app の外の host への遷移は
/// Safari (= 別の app) に渡り、 app へ戻る × が無い。 backend の file の口 (= `/file/…`。 HTML・画像) へ主の画面が移ると、
/// app の画面そのものが置き換わって戻れない。 Capacitor は遷移を決める前に plugin へ訊く (= `shouldOverrideLoad`) ので、
/// そこで取り消して閲覧の画面で開く。
///
/// ただし web のページ (= backend の外の host) と HTML のページ (= backend の `/file/open` の `path` が `.html` / `.htm`)
/// は、 閲覧の画面でなく OS の既定のブラウザ (= `UIApplication.open`) へ渡す。 閲覧の画面に残るのは backend の file の口の
/// 残り (= 画像など)。 資料 (= pdf・Office・tif)・画像・Markdown の path は画面がプレビューで開くので、 ここへは来ない。
///
/// 取り消すのは http(s) の遷移で、 新しい窓か、 主の画面が app の画面の外 (= 別の host か `/file/` の下) へ移る物だけ。
/// 一覧に在る別の backend への遷移も外の page と同じに扱う (= 先を変えるのは `ServersPlugin` だけ)。 行き先の決め方は
/// `PageRoute`。
/// http(s) でない物 (= `slack://`・`tel:`・`mailto:`) と、 app 自身の画面の遷移は、 Capacitor の既定に任せる。
@objc(PageSheetPlugin)
public class PageSheetPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "PageSheetPlugin"
    public let jsName = "PageSheet"
    public let pluginMethods: [CAPPluginMethod] = []

    override public func shouldOverrideLoad(_ navigationAction: WKNavigationAction) -> NSNumber? {
        guard let url = navigationAction.request.url, ["http", "https"].contains(url.scheme?.lowercased() ?? "") else {
            return nil
        }
        let newWindow = navigationAction.targetFrame == nil
        let screens = screenURLs()
        guard newWindow || navigationAction.targetFrame?.isMainFrame == true,
              PageRoute.leavesApp(url, screens: screens) || newWindow else {
            return nil
        }
        DispatchQueue.main.async { [weak self] in
            if PageRoute.opensInDefaultBrowser(url, screens: screens) {
                UIApplication.shared.open(url)
            } else {
                self?.present(url)
            }
        }
        return NSNumber(value: true)
    }

    /// 今の画面の backend (= 移っている途中は行き先も)。 持ち主は ServersPlugin で、 組む時に先が無ければ起動の設定の住所
    private func screenURLs() -> [URL] {
        let screens = (bridge?.plugin(withName: "Servers") as? ServersPlugin)?.screenURLs ?? []
        if !screens.isEmpty { return screens }
        return [bridge?.config.serverURL].compactMap { $0 }
    }

    private func present(_ url: URL) {
        guard var top = bridge?.viewController else { return }
        while let shown = top.presentedViewController {
            top = shown
        }
        let sheet = SFSafariViewController(url: url)
        sheet.dismissButtonStyle = .close
        top.present(sheet, animated: true)
    }
}
