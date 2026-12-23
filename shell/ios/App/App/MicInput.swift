import AVFoundation
import Capacitor
import UIKit

/// 入力だけの音声入力のマイク。app の中で 1 つ。
///
/// 画面 (= WKWebView) の `getUserMedia` と `AudioContext` は、WebKit が自分の音の設定を掛けて他の app の音を止める。
/// なのでマイクは app が取り、音は 16 kHz・1 チャンネル・512 標本の断片にして画面へ渡す。声の区間・言い終えの判定・
/// 文字にするのは画面がする。何が起きたら閉じて開くかは `MicInputState` が決め、ここはその通りに音を動かす。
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

    private var state = MicInputState()
    private var screen: Screen?
    private var engine: AVAudioEngine?
    /// 開くたびに増やす (= 前に開いた物の断片と、前の開き直しの続きを捨てる)
    private var generation = 0
    private var hasPiece = false

    private init() {
        watch()
    }

    /// 始める。断る時は理由を返す。
    func start(_ screen: Screen, call: MicInputState.Call, granted: Bool) -> MicInputState.Refusal? {
        let action = state.start(call: call, granted: granted)
        if case .refuse(let reason) = action { return reason }
        self.screen = screen
        if action == .open { open(announcing: false) }
        return nil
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
        perform(state.resume(.device))
    }

    private func perform(_ action: MicInputState.Action) {
        switch action {
        case .none, .refuse:
            break
        case .open:
            open(announcing: false)
        case .reopen:
            open(announcing: true)
        case .pause(let reason, let session):
            shut(session)
            tell("paused", reason.rawValue)
        case .close(let reason, let session):
            shut(session)
            // 自分で止めた画面と、居なくなった画面には知らせない
            if reason != .user && reason != .screenGone { tell("closed", reason.rawValue) }
            screen = nil
        }
    }

    /// 開いて、断片が届くのを待つ。届かなければ開き直し、それでも届かなければ諦めて閉じる。
    /// announcing = 一旦閉じた後の開き直し (= 開けた所で画面へ知らせる)
    private func open(announcing: Bool) {
        shut(.keep)
        let mine = generation
        Task { @MainActor in
            var announced = !announcing
            for attempt in 1...Self.attempts {
                guard mine == generation, state.isOpen else { return }
                do {
                    try run(mine)
                    if !announced {
                        announced = true
                        tell("resumed", "attempt \(attempt)")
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

    private func run(_ mine: Int) throws {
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
        let format = input.outputFormat(forBus: 0)
        // 形の無い入力に tap を付けると app が落ちる
        guard format.sampleRate > 0, format.channelCount > 0, let tap = MicTap(rate: format.sampleRate) else {
            throw NSError(domain: "MicInput", code: 1, userInfo: [NSLocalizedDescriptionKey: "no microphone input"])
        }
        input.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self] buffer, _ in
            let pieces = tap.pieces(from: buffer)
            guard !pieces.isEmpty else { return }
            DispatchQueue.main.async { self?.deliver(pieces, from: mine) }
        }
        self.engine = engine
        engine.prepare()
        try engine.start()
    }

    private func deliver(_ pieces: [Data], from mine: Int) {
        guard mine == generation, let screen else { return }
        guard screen.isThere() else {
            CAPLog.print("[MicInput] \(stamp()) the screen is gone")
            perform(state.close(.screenGone, call: BackgroundVoicePlugin.callKind))
            return
        }
        hasPiece = true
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
            mic.perform(mic.state.resume(.background))
            // 眠っていた間に終わった割り込みは、終わりの知らせが来ない事がある
            mic.perform(mic.state.resume(.interruption))
        }
        observe(AVAudioSession.interruptionNotification) { mic, note in
            // 眠りから戻った時に届く「眠らされていた」は、終わりの知らせが続かない (= 受けると閉じたままになる)
            if #available(iOS 14.5, *),
               note.userInfo?[AVAudioSessionInterruptionReasonKey] as? UInt
                == AVAudioSession.InterruptionReason.appWasSuspended.rawValue { return }
            let raw = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt
            switch raw.flatMap(AVAudioSession.InterruptionType.init) {
            case .began: mic.perform(mic.state.pause(.interruption, call: BackgroundVoicePlugin.callKind))
            case .ended: mic.perform(mic.state.resume(.interruption))
            default: break
            }
        }
        observe(AVAudioSession.routeChangeNotification) { mic, note in
            let raw = note.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt
            // 自分で掛けた設定の変化では開き直さない (= 繰り返しになる)
            switch raw.flatMap(AVAudioSession.RouteChangeReason.init) {
            case .newDeviceAvailable, .oldDeviceUnavailable: mic.perform(mic.state.routeChanged())
            default: break
            }
        }
        observe(.AVAudioEngineConfigurationChange) { mic, note in
            guard let engine = mic.engine, note.object as? AVAudioEngine === engine, !engine.isRunning else { return }
            mic.perform(mic.state.routeChanged())
        }
        observe(AVAudioSession.mediaServicesWereResetNotification) { mic, _ in
            mic.perform(mic.state.routeChanged())
        }
    }
}
