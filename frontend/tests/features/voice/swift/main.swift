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
    let state = running(.listenOnly)
    check("a playing call changes the sound under the microphone: opened again", state.routeChanged() == .reopen)
}
do {
    var state = running()
    let paused = state.pause(.device, call: .none)
    let second = state.pause(.device, call: .none)
    let early = state.resume(.device)
    let late = state.resume(.device)
    check("a device operation closes it and opens it again after the last one",
          paused == .pause(.device, .keep) && second == .none && early == .none && late == .reopen)
}
do {
    var state = running()
    let paused = state.pause(.background, call: .none)
    check("to the background: closed and the session given up", paused == .pause(.background, .inactive) && state.isWanted)
    check("back to the front: opened again", state.resume(.background) == .reopen)
    check("to the front with no interruption pending: nothing", state.resume(.interruption) == .none)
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
    let back = state.resume(.background)
    let ended = state.resume(.interruption)
    check("an interruption closes it, and it opens only when nothing holds it",
          began == .pause(.interruption, .keep) && gone == .none && back == .none && ended == .reopen)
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
          pressed == .none && state.resume(.device) == .reopen)
}
do {
    var state = running()
    check("the screen reloaded or moved away: closed",
          state.close(.screenGone, call: .none) == .close(.screenGone, .inactive))
    check("after closing, nothing opens it by itself",
          state.routeChanged() == .none && state.pause(.background, call: .none) == .none
              && state.resume(.background) == .none && state.close(.user, call: .none) == .none)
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
