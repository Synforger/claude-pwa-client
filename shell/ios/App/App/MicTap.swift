import AVFoundation

/// マイクから届く音を、画面へ渡す断片 (= 16 kHz・1 チャンネル・Float32 の 512 標本) にする。`MicInput` が開くたびに
/// 1 つ作り、音の thread だけが呼ぶ。
final class MicTap {
    /// 画面の声の区間の検出が読む速さ
    static let sampleRate = 16_000.0

    private let source: AVAudioFormat
    private let target: AVAudioFormat
    private let converter: AVAudioConverter
    private var cutter = PieceCutter()

    /// rate = マイクの音の速さ
    init?(rate: Double) {
        guard let source = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1),
              let target = AVAudioFormat(standardFormatWithSampleRate: Self.sampleRate, channels: 1),
              let converter = AVAudioConverter(from: source, to: target) else { return nil }
        self.source = source
        self.target = target
        self.converter = converter
    }

    func pieces(from buffer: AVAudioPCMBuffer) -> [Data] {
        // Voice-Processing I/O は複数のチャンネルを返す事がある: 声は 1 番目
        guard let samples = buffer.floatChannelData?[0],
              let mono = AVAudioPCMBuffer(pcmFormat: source, frameCapacity: buffer.frameLength),
              let out = AVAudioPCMBuffer(pcmFormat: target, frameCapacity: AVAudioFrameCount(
                Double(buffer.frameLength) * target.sampleRate / source.sampleRate) + 16) else { return [] }
        mono.frameLength = buffer.frameLength
        let into = mono.floatChannelData![0]
        for i in 0..<Int(buffer.frameLength) { into[i] = samples[i * buffer.stride] }
        var given = false
        var failure: NSError?
        converter.convert(to: out, error: &failure) { _, status in
            status.pointee = given ? .noDataNow : .haveData
            defer { given = true }
            return given ? nil : mono
        }
        guard failure == nil, let converted = out.floatChannelData?[0] else { return [] }
        return cutter.add(Array(UnsafeBufferPointer(start: converted, count: Int(out.frameLength))))
            .map { piece in piece.withUnsafeBufferPointer { Data(buffer: $0) } }
    }
}
