import AVFoundation
import Capacitor
import Foundation

/// 入力だけの音声入力で、画面が app のマイクを使う口。中身は `MicInput`。
///
/// 画面から呼ぶ口:
///   start()   マイクを開く。断る時は code が `denied` (= 許可が無い) か `call_running` (= マイクの点いた通話が在る)
///   stop()    閉じる
///   status()  今の点けている間の様子 { open, opens, restarts, pieces, lastTrigger, openMs }。無い値は null
/// 画面へ知らせる event (= start の前に受け手を付ける。受け手が居なくなったら app がマイクを閉じる。reason には引き金も入る):
///   piece { samples }         16 kHz・1 チャンネルの Float32 を 512 標本 (= base64)
///   state { state, reason }   paused (= 一旦閉じた) / resumed (= 開き直した) / closed (= 閉じきった)
@objc(MicInputPlugin)
public class MicInputPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "MicInputPlugin"
    public let jsName = "MicInput"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "start", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "stop", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "status", returnType: CAPPluginReturnPromise),
    ]

    @objc func start(_ call: CAPPluginCall) {
        requestPermission { [weak self] granted in
            Task { @MainActor in
                guard let self else { return }
                let screen = MicInput.Screen(
                    isThere: { [weak self] in self?.hasListeners("piece") ?? false },
                    piece: { [weak self] data in
                        self?.notifyListeners("piece", data: ["samples": data.base64EncodedString()])
                    },
                    state: { [weak self] state, reason in
                        self?.notifyListeners("state", data: ["state": state, "reason": reason])
                    })
                if let refusal = MicInput.shared.start(screen, call: BackgroundVoicePlugin.callKind, granted: granted) {
                    call.reject("the microphone was not opened: \(refusal.rawValue)", refusal.rawValue)
                } else {
                    call.resolve()
                }
            }
        }
    }

    @objc func stop(_ call: CAPPluginCall) {
        Task { @MainActor in
            MicInput.shared.stop()
            call.resolve()
        }
    }

    @objc func status(_ call: CAPPluginCall) {
        Task { @MainActor in
            call.resolve(MicInput.shared.status().mapValues { $0 as? JSValue ?? NSNull() })
        }
    }

    /// 許可の窓は、まだ訊いていない時の 1 度だけ出る
    private func requestPermission(_ done: @escaping (Bool) -> Void) {
        if #available(iOS 17.0, *) {
            AVAudioApplication.requestRecordPermission(completionHandler: done)
        } else {
            AVAudioSession.sharedInstance().requestRecordPermission(done)
        }
    }
}
