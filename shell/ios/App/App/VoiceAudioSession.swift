import AVFoundation
import Capacitor

/// app の声の音の設定 (= AVAudioSession) を掛ける 1 か所。入力だけのマイク (`MicInput`) と、声を流すだけの通話の部品
/// (`ListenOnlyAudioDevice`) がここを通る。マイクの点いた通話の設定は、同じ形を WebRTC が掛ける
/// (`useOneAudioSession`)。
///
/// 入力だけのマイクが開いている間は、ほかの使い手は再生だけ (= `.playback`) にも、使うのをやめる
/// (= `setActive(false)`) にもしない。どちらもマイクが落ちる。main と WebRTC の thread が呼ぶので lock で守る。
enum VoiceAudioSession {
    private static let lock = NSLock()
    private static var isRecording = false

    /// 入力だけのマイク用: 通話と同じ形にする (= エコー消しが効き、他の app の音は止めない)
    static func takeForMicInput() throws {
        try locked {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playAndRecord, mode: .videoChat,
                                    options: [.allowBluetoothHFP, .mixWithOthers])
            try session.setActive(true)
            isRecording = true
        }
    }

    /// 入力だけのマイクを閉じた後に、残っている使い手に合わせる
    static func leaveMicInput(_ next: MicInputState.Session) {
        locked {
            isRecording = false
            do {
                switch next {
                case .keep: break
                case .playback: try setPlayback()
                case .inactive: try deactivate()
                }
            } catch {
                CAPLog.print("[VoiceAudioSession] \(stamp()) could not settle the session: \(error)")
            }
        }
    }

    /// 声を流すだけの通話の部品が鳴らす前に呼ぶ
    static func takeForPlayback() throws {
        try locked {
            if isRecording {
                try AVAudioSession.sharedInstance().setActive(true)
            } else {
                try setPlayback()
            }
        }
    }

    /// 声を流すだけの通話が終わった
    static func leavePlayback() {
        locked {
            guard !isRecording else { return }
            try? deactivate()
        }
    }

    private static func setPlayback() throws {
        let session = AVAudioSession.sharedInstance()
        try session.setCategory(.playback, mode: .spokenAudio, options: [.mixWithOthers])
        try session.setActive(true)
    }

    private static func deactivate() throws {
        try AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }

    private static func locked<T>(_ body: () throws -> T) rethrows -> T {
        lock.lock()
        defer { lock.unlock() }
        return try body()
    }
}
