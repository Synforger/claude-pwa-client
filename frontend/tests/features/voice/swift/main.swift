// 入力だけのマイクの、音にも画面にも触らない部分を当てる。`micInputApp.swift.test.js` が swiftc で組んで流す。
// 1 件ずつ「ok <名前>」か「FAIL <名前>」を出す。
import AVFoundation

func check(_ name: String, _ passed: Bool) {
    print("\(passed ? "ok" : "FAIL") \(name)")
}

/// 点けた状態を作る
func running(_ call: MicInputState.Call = .none) -> MicInputState {
    var state = MicInputState()
    _ = state.start(call: call, granted: true)
    return state
}

let builtIn = "Built-In Microphone"
let headset = "Wired Headset Microphone"

/// engine が自分で止まる形の変化を、`time` 秒の時に届ける
func change(_ state: inout MicInputState, at time: Double) -> MicInputState.Action {
    state.engineChanged(isRunning: false, call: .none, now: time)
}

// 場合わけの表の 1 行ずつ
do {
    var state = MicInputState()
    check("nothing running: the press opens the microphone", state.start(call: .none, granted: true) == .open && state.isOpen)
}
do {
    var state = MicInputState()
    check("permission refused: nothing opens", state.start(call: .none, granted: false) == .refuse(.denied) && !state.isWanted)
}
do {
    var state = MicInputState()
    let opened = state.start(call: .listenOnly, granted: true)
    check("a call that only plays: the microphone is added, and closing goes back to playback",
          opened == .open && state.close(.user, call: .listenOnly) == .close(.user, .playback))
}
do {
    var state = MicInputState()
    check("a call with the microphone on: refused as call_running",
          state.start(call: .microphone, granted: true) == .refuse(.callRunning) && !state.isWanted)
}
do {
    var state = running()
    check("a call takes the microphone (started, or turned on from the picture): closed, the session left to the call",
          state.close(.call, call: .microphone) == .close(.call, .keep) && !state.isOpen)
}
do {
    var state = running(.listenOnly)
    check("a playing call changes the sound under the microphone: the same engine started again",
          state.engineChanged(isRunning: false, call: .listenOnly, now: 0) == .restart(.engineChange)
              && state.lastTrigger == .engineChange)
}
do {
    var state = running()
    check("a change the engine kept running through: nothing",
          state.engineChanged(isRunning: true, call: .none, now: 0) == .none && state.lastTrigger == nil)
}
do {
    // 実機で起きた事: 開く → 自分の開いた変化が届く、の繰り返し。新しい engine は起こすたびに形の変化と経路の知らせを出し、
    // 起こし直した engine は形が落ち着いていて何も出さない
    var state = running()
    var reopens = 0
    var restarts = 0
    var changes = 1
    var time = 0.0
    while changes > 0 && time < 20 {
        changes -= 1
        time += 0.6
        if state.routeChanged(openedPort: builtIn, currentPort: builtIn, call: .none, now: time) != .none { reopens += 1 }
        switch change(&state, at: time) {
        case .reopen: reopens += 1; changes += 1
        case .restart: restarts += 1
        default: break
        }
    }
    check("the changes made by its own opening end with one restart of the engine (restarts \(restarts), reopens \(reopens))",
          restarts == 1 && reopens == 0 && state.isOpen)
}
do {
    // 起こし直しても変化が出続ける時の歯止め
    var state = running()
    var restarts = 0
    var time = 0.0
    var action = MicInputState.Action.none
    while time < 20 {
        time += 0.6
        action = change(&state, at: time)
        if action != .restart(.engineChange) { break }
        restarts += 1
    }
    check("changes that keep coming every 0.6 s close it within 10 s (restarts \(restarts), closed at \(String(format: "%.1f", time)) s)",
          restarts == 4 && time < 10 && action == .close(.unsteady, .inactive) && !state.isWanted
              && state.lastTrigger == .engineChange && change(&state, at: time + 0.6) == .none)
}
do {
    var state = running()
    let route = state.routeChanged(openedPort: builtIn, currentPort: headset, call: .none, now: 0)
    let reset = state.servicesReset(call: .none, now: 1)
    let engine = change(&state, at: 2)
    _ = state.pause(.device, call: .none)
    let device = state.resume(.device, call: .none, now: 3)
    _ = state.pause(.background, call: .none)
    let fifth = state.resume(.background, call: .none, now: 4)
    check("the limit counts every cause together",
          route == .reopen(.route) && reset == .reopen(.servicesReset) && engine == .restart(.engineChange)
              && device == .reopen(.device) && fifth == .close(.unsteady, .inactive))
}
do {
    var state = running()
    let actions = (0..<20).map { change(&state, at: Double($0) * 3) }
    check("changes now and then never close it", actions.allSatisfy { $0 == .restart(.engineChange) })
}
do {
    var state = running()
    for i in 0..<4 { _ = change(&state, at: Double(i)) }
    _ = state.start(call: .none, granted: true)
    check("pressing again counts from none", change(&state, at: 4) == .restart(.engineChange))
}
do {
    var state = running()
    let plugged = state.routeChanged(openedPort: builtIn, currentPort: headset, call: .none, now: 0)
    let unplugged = state.routeChanged(openedPort: headset, currentPort: builtIn, call: .none, now: 30)
    let gone = state.routeChanged(openedPort: builtIn, currentPort: nil, call: .none, now: 60)
    check("earphones plugged in or out change the input: opened again",
          plugged == .reopen(.route) && unplugged == .reopen(.route) && gone == .reopen(.route))
}
do {
    var state = running()
    let paused = state.pause(.device, call: .none)
    let second = state.pause(.device, call: .none)
    let early = state.resume(.device, call: .none, now: 0)
    let late = state.resume(.device, call: .none, now: 0)
    check("a device operation closes it and opens it again after the last one",
          paused == .pause(.device, .keep) && second == .none && early == .none && late == .reopen(.device))
}
do {
    var state = running()
    let paused = state.pause(.background, call: .none)
    check("to the background: closed and the session given up", paused == .pause(.background, .inactive) && state.isWanted)
    check("back to the front: opened again", state.resume(.background, call: .none, now: 0) == .reopen(.background))
    check("to the front with no interruption pending: nothing", state.resume(.interruption, call: .none, now: 0) == .none)
}
do {
    var state = running(.listenOnly)
    check("to the background during a playing call: back to playback",
          state.pause(.background, call: .listenOnly) == .pause(.background, .playback))
}
do {
    var state = running()
    let began = state.pause(.interruption, call: .none)
    let gone = state.pause(.background, call: .none)
    let back = state.resume(.background, call: .none, now: 0)
    let ended = state.resume(.interruption, call: .none, now: 0)
    check("an interruption closes it, and it opens only when nothing holds it",
          began == .pause(.interruption, .keep) && gone == .none && back == .none && ended == .reopen(.interruption))
}
do {
    var state = running()
    _ = state.pause(.interruption, call: .none)
    check("pressing again after an interruption whose end never came opens it",
          state.start(call: .none, granted: true) == .open)
}
do {
    var state = MicInputState()
    _ = state.pause(.device, call: .none)
    let pressed = state.start(call: .none, granted: true)
    check("pressed during a device operation: opens when the operation ends",
          pressed == .none && state.resume(.device, call: .none, now: 0) == .reopen(.device))
}
do {
    var state = running()
    check("the screen reloaded or moved away: closed",
          state.close(.screenGone, call: .none) == .close(.screenGone, .inactive))
    check("after closing, nothing opens it by itself",
          change(&state, at: 0) == .none && state.servicesReset(call: .none, now: 0) == .none
              && state.routeChanged(openedPort: builtIn, currentPort: headset, call: .none, now: 0) == .none
              && state.pause(.background, call: .none) == .none
              && state.resume(.background, call: .none, now: 0) == .none && state.close(.user, call: .none) == .none)
}

do {
    var state = running()
    _ = state.pause(.device, call: .none)
    check("stopped during a device operation: the session is left to it",
          state.close(.user, call: .none) == .close(.user, .keep))
}

// 通話を続けられない error
check("an error that says fatal false leaves the call", !CallError.isFatal(#"{"fatal":false,"error":"one sentence"}"#))
check("any other error ends the call", CallError.isFatal(#"{"fatal":true}"#) && CallError.isFatal("lost") && CallError.isFatal(nil))

// 断片
do {
    var cutter = PieceCutter()
    let first = cutter.add((0..<700).map(Float.init))
    let second = cutter.add((700..<1536).map(Float.init))
    let pieces = first + second
    check("pieces are 512 samples, in order, with the rest kept for the next",
          first.count == 1 && pieces.count == 3 && pieces.allSatisfy { $0.count == 512 }
              && pieces.flatMap { $0 } == (0..<1536).map(Float.init))
}

// マイクの音 (= 48 kHz の複数チャンネル) を 16 kHz の 1 チャンネルの断片にする
do {
    let layout = AVAudioChannelLayout(layoutTag: kAudioChannelLayoutTag_DiscreteInOrder | 3)!
    let format = AVAudioFormat(standardFormatWithSampleRate: 48_000, channelLayout: layout)
    let tap = MicTap(rate: 48_000)!
    var pieces: [Data] = []
    for _ in 0..<10 {
        let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 4_800)!
        buffer.frameLength = 4_800
        for channel in 0..<3 {
            for i in 0..<4_800 { buffer.floatChannelData![channel][i] = channel == 0 ? 0.5 : -0.5 }
        }
        pieces += tap.pieces(from: buffer)
    }
    let samples = pieces.flatMap { data in data.withUnsafeBytes { Array($0.bindMemory(to: Float.self)) } }
    // 1 秒の音は 16000 標本 = 31 個の断片。変換の遅れの分だけ 1 個少ない事がある
    check("one second of 48 kHz sound becomes about one second of 16 kHz pieces",
          (30...31).contains(pieces.count) && pieces.allSatisfy { $0.count == 512 * 4 })
    check("the voice is taken from the first channel",
          !samples.isEmpty && samples.dropFirst(512).allSatisfy { abs($0 - 0.5) < 0.01 })
}
