/// 音の標本を溜めて、画面の声の区間の検出が読む長さ (= Silero VAD v5 の 512 標本) の断片に切る。`MicInput` が使う。
struct PieceCutter {
    static let length = 512
    private var held: [Float] = []

    /// 足して、揃った断片を古い順に返す (= 余りは次に足す分の頭になる)
    mutating func add(_ samples: [Float]) -> [[Float]] {
        held.append(contentsOf: samples)
        var pieces: [[Float]] = []
        var start = 0
        while held.count - start >= Self.length {
            pieces.append(Array(held[start..<start + Self.length]))
            start += Self.length
        }
        held.removeFirst(start)
        return pieces
    }
}
