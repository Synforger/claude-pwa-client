/// 入力だけのマイクの今と、起きた事への動き (= 場合わけの表。`docs/reference/voice.md`)。
///
/// 音にも画面にも触らない計算で、`MicInput` が呼ぶ。試験は `swiftc` で直に当てる。
struct MicInputState {
    /// app が持っている通話
    enum Call { case none, listenOnly, microphone }
    /// マイクを一旦閉じて、後で開き直す理由
    enum Pause: String { case background, interruption, device }
    /// 閉じきる理由
    enum Stop: String {
        case user, call, lost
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
        case reopen
    }

    /// 人が点けている (= 一旦閉じている間も真)
    private(set) var isWanted = false
    private var isBackground = false
    private var isInterrupted = false
    private var deviceOperations = 0

    /// マイクを開いているはずか
    var isOpen: Bool { isWanted && !isBackground && !isInterrupted && deviceOperations == 0 }

    mutating func start(call: Call, granted: Bool) -> Action {
        if call == .microphone { return .refuse(.callRunning) }
        if !granted { return .refuse(.denied) }
        isWanted = true
        // 押せたのは前に出ている時なので、届かなかった「戻った」「割り込みが終わった」は忘れる
        isBackground = false
        isInterrupted = false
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
        // 割り込みの間は設定を変えられず、端末の操作は自分で設定を掛ける
        return .pause(reason, reason == .background ? Self.session(for: call) : .keep)
    }

    mutating func resume(_ reason: Pause) -> Action {
        let wasOpen = isOpen
        switch reason {
        case .background: isBackground = false
        case .interruption: isInterrupted = false
        case .device: deviceOperations = max(deviceOperations - 1, 0)
        }
        return !wasOpen && isOpen ? .reopen : .none
    }

    /// 経路の変化・音の部品の作り直し
    func routeChanged() -> Action { isOpen ? .reopen : .none }

    private static func session(for call: Call) -> Session {
        switch call {
        case .none: return .inactive
        case .listenOnly: return .playback
        case .microphone: return .keep
        }
    }
}
