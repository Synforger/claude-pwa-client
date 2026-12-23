import Capacitor
import UIKit

/// Capacitor の画面に、 この app の中にある plugin を登録する (= npm の plugin でない物は自動では載らない)。
class AppViewController: CAPBridgeViewController {
    private let servers = ServersPlugin()

    // Start from the server shown last (Capacitor's own configuration names the primary one).
    override open func instanceDescriptor() -> InstanceDescriptor {
        let descriptor = super.instanceDescriptor()
        if let start = servers.startURL { descriptor.serverURL = start.absoluteString }
        return descriptor
    }

    override open func capacitorDidLoad() {
        // before the plugins that ask it (PageSheet, AppLink)
        bridge?.registerPluginInstance(servers)
        if let webView { servers.watchScreen(webView) }
        bridge?.registerPluginInstance(BackgroundVoicePlugin())
        bridge?.registerPluginInstance(AppLinkPlugin())
        bridge?.registerPluginInstance(MicInputPlugin())
        // 開いた web の page と HTML を既定のブラウザで、 残りを「完了」 で戻れる app の中の閲覧の画面で開く (= 中身は PageSheetPlugin)
        bridge?.registerPluginInstance(PageSheetPlugin())
        // app が出した通知を、 前に出ている時も出す (= Capacitor の既定は「出さない」。 中身は NotificationPresenter)
        bridge?.notificationRouter.localNotificationHandler = NotificationPresenter.shared
    }
}
