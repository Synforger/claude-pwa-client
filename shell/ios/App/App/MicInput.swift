import AVFoundation
import Capacitor
import UIKit

/// 入力だけの音声入力のマイク。app の中で 1 つ。
///
/// 画面 (= WKWebView) の `getUserMedia` と `AudioContext` は、WebKit が自分の音の設定を掛けて他の app の音を止める。
/// なのでマイクは app が取り、音は 16 kHz・1 チャンネル・512 標本の断片にして画面へ渡す。声の区間・言い終えの判定・
/// 文字にするのは画面がする。何が起きたら閉じて開くか・起こし直すかは `MicInputState` が決め、ここはその通りに音を動かす。
///
/// エコー消しは通話と同じ Voice-Processing I/O で、他の app の音を下げる度合いは一番小さくする。
@MainActor final class MicInput {
    static let shared = MicInput()

    /// 画面の側 (= `MicInputPlugin`)
    struct Screen {
        /// 断片を受ける画面がまだ在るか (= 読み込み直し・別の先への移動で受け手が消える)
        let isThere: () -> Bool
        let piece: (_ samples: Data) -> Void
        let state: (_ state: String, _ reason: String) -> Void
    }

    /// 開き直しを試す回数と、1 回ごとに断片を待つ長さ (= iOS がマイクを返すのは戻った瞬間ではなく数秒の間)
    private static let attempts = 4
    private static let pieceWait: UInt64 = 1_500_000_000

    /// 今の点けている間の数 (= `status()` が返す。始めるたびに 0 に戻す)
    private struct Count {
        /// 新しく起こした engine の数
        var opens = 0
        /// 同じ engine を起こし直そうとした数
        var restarts = 0
        var pieces = 0
        /// 最後に開き始めてから、最初の断片が届くまで
        var openMs: Int?
    }

    private var state = MicInputState()
    private var screen: Screen?
    private var engine: AVAudioEngine?
    /// tap を付けた時の入力の形
    private var tapFormat: AVAudioFormat?
    /// 開いた時の入力の口の uid
    private var openedPort: String?
    /// 開くか起こし直すたびに増やす (= 前の「断片を待つ」の続きを捨てる)
    private var generation = 0
    private var hasPiece = false
    /// 画面へまだ知らせていない、開き直しの引き金
    private var announcement: MicInputState.Trigger?
    /// 開き始めた時刻 (= 最初の断片が届くまで持つ)
    private var openedAt: TimeInterval?
    private var count = Count()

    private static var now: TimeInterval { ProcessInfo.processInfo.systemUptime }

    private init() {
        watch()
    }

    /// 始める。断る時は理由を返す。
    func start(_ screen: Screen, call: MicInputState.Call, granted: Bool) -> MicInputState.Refusal? {
        let action = state.start(call: call, granted: granted)
        if case .refuse(let reason) = action { return reason }
        self.screen = screen
        count = Count()
        if action == .open { open(after: nil) }
        return nil
    }

    /// 今の点けている間の様子。音と文は入らない
    func status() -> [String: Any?] {
        ["open": state.isOpen && engine?.isRunning == true, "opens": count.opens, "restarts": count.restarts,
         "pieces": count.pieces, "lastTrigger": state.lastTrigger?.rawValue, "openMs": count.openMs]
    }

    func stop() {
        perform(state.close(.user, call: BackgroundVoicePlugin.callKind))
    }

    /// 通話のマイクが入る前に呼ぶ (= 閉じて、音の設定を通話へ渡す)
    func closeForCall() {
        perform(state.close(.call, call: BackgroundVoicePlugin.callKind))
    }

    /// 端末の操作がマイクかスピーカーを使う間 (= `withCallPaused`)
    func beginDeviceOperation() {
        perform(state.pause(.device, call: BackgroundVoicePlugin.callKind))
    }

    func endDeviceOperation() {
        resume(.device)
    }

    private func resume(_ reason: MicInputState.Pause) {
        perform(state.resume(reason, call: BackgroundVoicePlugin.callKind, now: Self.now))
    }

    private func perform(_ action: MicInputState.Action) {
        switch action {
        case .none, .refuse:
            break
        case .open:
            open(after: nil)
        case .reopen(let trigger):
            open(after: trigger)
        case .restart:
            count.restarts += 1
            waitForPiece(restarting: true)
        case .pause(let reason, let session):
            shut(session)
            tell("paused", reason.rawValue)
        case .close(let reason, let session):
            shut(session)
            // 自分で止めた画面と、居なくなった画面には知らせない
            if reason != .user && reason != .screenGone { tell("closed", closedText(reason)) }
            screen = nil
        }
    }

    /// 閉じた理由。音の側の都合で閉じた時は、引き金も添える
    private func closedText(_ reason: MicInputState.Stop) -> String {
        guard reason == .lost || reason == .unsteady, let trigger = state.lastTrigger else { return reason.rawValue }
        return "\(reason.rawValue) (\(trigger.rawValue))"
    }

    /// 新しい engine で開く。trigger = 一旦閉じた後の開き直しの引き金 (= 開けた所で画面へ知らせる)
    private func open(after trigger: MicInputState.Trigger?) {
        shut(.keep)
        announcement = trigger
        // 開くまでの間に届く同じ口の知らせで、もう 1 度開き直さない
        openedPort = Self.inputPort()
        openedAt = Self.now
        waitForPiece(restarting: false)
    }

    /// engine を起こして断片が届くのを待つ。届かなければ開き直し、それでも届かなければ諦めて閉じる。
    /// restarting = 1 回目は今の engine を起こし直す
    private func waitForPiece(restarting: Bool) {
        generation += 1
        let mine = generation
        hasPiece = false
        Task { @MainActor in
            for attempt in 1...Self.attempts {
                guard mine == generation, state.isOpen else { return }
                // 起こし直しで音が戻らなければ開き直しになる (= 画面へ知らせる)
                if restarting && attempt == 2 { announcement = .engineChange }
                do {
                    if restarting && attempt == 1 { try restart() } else { try run() }
                    if let trigger = announcement {
                        announcement = nil
                        tell("resumed", "\(trigger.rawValue) (attempt \(attempt))")
                    }
                } catch {
                    CAPLog.print("[MicInput] \(stamp()) could not open (\(attempt)): \(error)")
                }
                try? await Task.sleep(nanoseconds: Self.pieceWait)
                guard mine == generation, state.isOpen else { return }
                if hasPiece { return }
                stopEngine()
            }
            CAPLog.print("[MicInput] \(stamp()) gave up: no sound came")
            perform(state.close(.lost, call: BackgroundVoicePlugin.callKind))
        }
    }

    private func run() throws {
        try VoiceAudioSession.takeForMicInput()
        let engine = AVAudioEngine()
        let input = engine.inputNode
        try input.setVoiceProcessingEnabled(true)
        if #available(iOS 17.0, *) {
            input.voiceProcessingOtherAudioDuckingConfiguration = AVAudioVoiceProcessingOtherAudioDuckingConfiguration(
                enableAdvancedDucking: false, duckingLevel: .min)
        }
        // Voice-Processing I/O は出力の側も要る (= mainMixerNode に触ると出力へつながる。何も鳴らさない)
        _ = engine.mainMixerNode
        try attachTap(to: engine)
        self.engine = engine
        engine.prepare()
        try engine.start()
        count.opens += 1
        openedPort = Self.inputPort()
    }

    /// 形の変化で止まった engine を、そのまま起こし直す。入力の形が変わっていれば tap と変換を付け直す
    private func restart() throws {
        guard let engine else { throw Self.failure("no engine to start again") }
        if Self.tapFormat(of: engine.inputNode) != tapFormat {
            engine.inputNode.removeTap(onBus: 0)
            try attachTap(to: engine)
        }
        engine.prepare()
        try engine.start()
    }

    private func attachTap(to engine: AVAudioEngine) throws {
        let format = Self.tapFormat(of: engine.inputNode)
        // 形の無い入力に tap を付けると app が落ちる
        guard format.sampleRate > 0, format.channelCount > 0, let tap = MicTap(rate: format.sampleRate) else {
            throw Self.failure("no microphone input")
        }
        engine.inputNode.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self, weak engine] buffer, _ in
            let pieces = tap.pieces(from: buffer)
            guard !pieces.isEmpty else { return }
            DispatchQueue.main.async { self?.deliver(pieces, from: engine) }
        }
        tapFormat = format
    }

    /// tap に渡す形。形が変わった後は出力の側が前の形のままの事があり、速さが hardware (= 入力の側) と違う tap は
    /// app を落とすので、その時は入力の側の形にする
    private static func tapFormat(of input: AVAudioInputNode) -> AVAudioFormat {
        let hardware = input.inputFormat(forBus: 0)
        let format = input.outputFormat(forBus: 0)
        return format.sampleRate == hardware.sampleRate ? format : hardware
    }

    private static func inputPort() -> String? {
        AVAudioSession.sharedInstance().currentRoute.inputs.first?.uid
    }

    private static func failure(_ message: String) -> NSError {
        NSError(domain: "MicInput", code: 1, userInfo: [NSLocalizedDescriptionKey: message])
    }

    private func deliver(_ pieces: [Data], from source: AVAudioEngine?) {
        // 手放した engine の断片は捨てる
        guard let source, source === engine, let screen else { return }
        guard screen.isThere() else {
            CAPLog.print("[MicInput] \(stamp()) the screen is gone")
            perform(state.close(.screenGone, call: BackgroundVoicePlugin.callKind))
            return
        }
        hasPiece = true
        if let openedAt {
            count.openMs = Int((Self.now - openedAt) * 1000)
            self.openedAt = nil
        }
        count.pieces += pieces.count
        pieces.forEach(screen.piece)
    }

    private func shut(_ session: MicInputState.Session) {
        generation += 1
        stopEngine()
        VoiceAudioSession.leaveMicInput(session)
    }

    private func stopEngine() {
        hasPiece = false
        guard let engine else { return }
        self.engine = nil
        engine.inputNode.removeTap(onBus: 0)
        engine.stop()
    }

    private func tell(_ name: String, _ reason: String) {
        CAPLog.print("[MicInput] \(stamp()) \(name) (\(reason))")
        screen?.state(name, reason)
    }

    /// 裏と前・割り込み・経路の変化・音の仕組みの作り直し
    private func watch() {
        let center = NotificationCenter.default
        let observe = { (name: Notification.Name, handle: @escaping @MainActor (MicInput, Notification) -> Void) in
            _ = center.addObserver(forName: name, object: nil, queue: .main) { note in
                MainActor.assumeIsolated { handle(MicInput.shared, note) }
            }
        }
        observe(UIApplication.didEnterBackgroundNotification) { mic, _ in
            mic.perform(mic.state.pause(.background, call: BackgroundVoicePlugin.callKind))
        }
        observe(UIApplication.didBecomeActiveNotification) { mic, _ in
            mic.resume(.background)
            // 眠っていた間に終わった割り込みは、終わりの知らせが来ない事がある
            mic.resume(.interruption)
        }
        observe(AVAudioSession.interruptionNotification) { mic, note in
            // 眠りから戻った時に届く「眠らされていた」は、終わりの知らせが続かない (= 受けると閉じたままになる)
            if #available(iOS 14.5, *),
               note.userInfo?[AVAudioSessionInterruptionReasonKey] as? UInt
                == AVAudioSession.InterruptionReason.appWasSuspended.rawValue { return }
            let raw = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt
            switch raw.flatMap(AVAudioSession.InterruptionType.init) {
            case .began: mic.perform(mic.state.pause(.interruption, call: BackgroundVoicePlugin.callKind))
            case .ended: mic.resume(.interruption)
            default: break
            }
        }
        observe(AVAudioSession.routeChangeNotification) { mic, note in
            let raw = note.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt
            // 自分で掛けた設定の変化では開き直さない (= 繰り返しになる)
            switch raw.flatMap(AVAudioSession.RouteChangeReason.init) {
            case .newDeviceAvailable, .oldDeviceUnavailable:
                mic.perform(mic.state.routeChanged(openedPort: mic.openedPort, currentPort: Self.inputPort(),
                                                   call: BackgroundVoicePlugin.callKind, now: Self.now))
            default: break
            }
        }
        observe(.AVAudioEngineConfigurationChange) { mic, note in
            let source = note.object as? AVAudioEngine
            // この知らせの処理の中で engine を手放すと固まる事がある (= Apple の文書)。抜けてから動く
            Task { @MainActor in
                guard let engine = mic.engine, source === engine else { return }
                mic.perform(mic.state.engineChanged(isRunning: engine.isRunning,
                                                    call: BackgroundVoicePlugin.callKind, now: Self.now))
            }
        }
        observe(AVAudioSession.mediaServicesWereResetNotification) { mic, _ in
            mic.perform(mic.state.servicesReset(call: BackgroundVoicePlugin.callKind, now: Self.now))
        }
    }
}
