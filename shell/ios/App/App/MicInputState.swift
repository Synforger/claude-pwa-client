import Foundation

/// 入力だけのマイクの今と、起きた事への動き (= 場合わけの表。`docs/reference/voice.md`)。
///
/// 音にも画面にも触らない計算で、`MicInput` が呼ぶ。試験は `swiftc` で直に当てる。
///
/// engine の形の変化は同じ engine を起こし直し、経路の変化は入力の口が変わった時だけ開き直す。開き直しと起こし直しは、
/// 原因が何でも短い間に続けば閉じる (= 自分の開いた変化に反応し続けない)。
struct MicInputState {
    /// app が持っている通話
    enum Call { case none, listenOnly, microphone }
    /// マイクを一旦閉じて、後で開き直す理由
    enum Pause: String { case background, interruption, device }
    /// マイクを閉じた・開き直した・起こし直した引き金 (= 記録に残す名前)
    enum Trigger: String {
        case route, background, interruption, device
        case engineChange = "engine_change"
        case servicesReset = "services_reset"
    }
    /// 閉じきる理由 (`unsteady` = 開き直しと起こし直しが続いた)
    enum Stop: String {
        case user, call, lost, unsteady
        case screenGone = "screen_gone"
    }
    /// 閉じた後の音の設定: そのまま / 再生だけに戻す / 使うのをやめる
    enum Session: Equatable { case keep, playback, inactive }
    /// 始められない理由
    enum Refusal: String {
        case denied
        case callRunning = "call_running"
    }
    enum Action: Equatable {
        case none
        case refuse(Refusal)
        case open
        case close(Stop, Session)
        case pause(Pause, Session)
        /// 新しい engine で開き直す
        case reopen(Trigger)
        /// 同じ engine を起こし直す
        case restart(Trigger)
    }

    /// `reopenWindow` 秒の間に許す、開き直しと起こし直しの合わせた回数。超えたら閉じる
    static let reopenLimit = 4
    static let reopenWindow: TimeInterval = 10

    /// 人が点けている (= 一旦閉じている間も真)
    private(set) var isWanted = false
    private var isBackground = false
    private var isInterrupted = false
    private var deviceOperations = 0
    /// 今の点けている間で、最後にマイクを動かした引き金
    private(set) var lastTrigger: Trigger?
    /// `reopenWindow` の中の、開き直しと起こし直しの時刻
    private var reopenTimes: [TimeInterval] = []

    /// マイクを開いているはずか
    var isOpen: Bool { isWanted && !isBackground && !isInterrupted && deviceOperations == 0 }

    mutating func start(call: Call, granted: Bool) -> Action {
        if call == .microphone { return .refuse(.callRunning) }
        if !granted { return .refuse(.denied) }
        isWanted = true
        // 押せたのは前に出ている時なので、届かなかった「戻った」「割り込みが終わった」は忘れる
        isBackground = false
        isInterrupted = false
        lastTrigger = nil
        reopenTimes = []
        return deviceOperations == 0 ? .open : .none
    }

    mutating func close(_ reason: Stop, call: Call) -> Action {
        guard isWanted else { return .none }
        isWanted = false
        // 通話へ渡す時は、同じ形の設定を通話が使うので触らない
        // 端末の操作の最中の設定は、その操作の物
        return .close(reason, reason == .call || deviceOperations > 0 ? .keep : Self.session(for: call))
    }

    mutating func pause(_ reason: Pause, call: Call) -> Action {
        let wasOpen = isOpen
        switch reason {
        case .background: isBackground = true
        case .interruption: isInterrupted = true
        case .device: deviceOperations += 1
        }
        guard wasOpen else { return .none }
        lastTrigger = Trigger(rawValue: reason.rawValue)
        // 割り込みの間は設定を変えられず、端末の操作は自分で設定を掛ける
        return .pause(reason, reason == .background ? Self.session(for: call) : .keep)
    }

    mutating func resume(_ reason: Pause, call: Call, now: TimeInterval) -> Action {
        let wasOpen = isOpen
        switch reason {
        case .background: isBackground = false
        case .interruption: isInterrupted = false
        case .device: deviceOperations = max(deviceOperations - 1, 0)
        }
        guard !wasOpen, isOpen, let trigger = Trigger(rawValue: reason.rawValue) else { return .none }
        return again(.reopen(trigger), by: trigger, call: call, now: now)
    }

    /// 音の経路の変化。ports = 入力の口の uid (開いた時と今)。自分が開いた直後に届く変化は、口が同じなので何もしない
    mutating func routeChanged(openedPort: String?, currentPort: String?, call: Call, now: TimeInterval) -> Action {
        guard isOpen, openedPort != currentPort else { return .none }
        return again(.reopen(.route), by: .route, call: call, now: now)
    }

    /// engine の入出力の形の変化。engine は自分で止まるので、止まっていなければ何もしない
    mutating func engineChanged(isRunning: Bool, call: Call, now: TimeInterval) -> Action {
        guard isOpen, !isRunning else { return .none }
        return again(.restart(.engineChange), by: .engineChange, call: call, now: now)
    }

    /// 音の仕組みの作り直し (= 前の engine は使えない)
    mutating func servicesReset(call: Call, now: TimeInterval) -> Action {
        guard isOpen else { return .none }
        return again(.reopen(.servicesReset), by: .servicesReset, call: call, now: now)
    }

    /// 開き直しか起こし直しを 1 回数え、続きすぎたら代わりに閉じる
    private mutating func again(_ action: Action, by trigger: Trigger, call: Call, now: TimeInterval) -> Action {
        lastTrigger = trigger
        reopenTimes = reopenTimes.filter { now - $0 < Self.reopenWindow } + [now]
        return reopenTimes.count > Self.reopenLimit ? close(.unsteady, call: call) : action
    }

    private static func session(for call: Call) -> Session {
        switch call {
        case .none: return .inactive
        case .listenOnly: return .playback
        case .microphone: return .keep
        }
    }
}
