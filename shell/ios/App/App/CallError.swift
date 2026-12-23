import Foundation

/// 通話の error が、通話を続けられない物か。`BackgroundVoicePlugin` が呼ぶ。
enum CallError {
    /// data = Pipecat の error の中身の JSON。`"fatal": false` と書いてある時だけ続けられる
    static func isFatal(_ data: String?) -> Bool {
        guard let data = data?.data(using: .utf8),
              let body = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let fatal = body["fatal"] as? Bool else { return true }
        return fatal
    }
}
