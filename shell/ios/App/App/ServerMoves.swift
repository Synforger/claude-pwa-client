/// Which server the screen of the app is on, where it is moving to, and the link waiting for the screen of its server.
/// It only decides: each event answers with what to do next, and `ServersPlugin` does it (asks the server, loads the
/// screen, tells the person). `Held` is what a waiting link hands over once the screen it belongs to is there.
///
/// A move asks the destination first and loads it only after an answer, because starting a load takes away every
/// listener of the screen that is shown: after that, a failure leaves a screen that hears nothing, so the screen of the
/// server it came from is loaded again.
struct ServerMoves<Held> {
    /// Who asked for the move, which says who is told that the destination does not answer.
    enum Asker: Equatable {
        /// The button of the screen (`Servers.open`): its call is answered, and the screen stays as it is.
        case screen
        /// A link that opened the app.
        case link
        /// The window shown when a server does not answer.
        case window
    }

    enum Action {
        case probe(Int)
        case load(Int)
        /// The screen of this server is there: start from it the next time.
        case remember(Int)
        /// The screen the link belongs to is there (or about to be): hand the link over.
        case deliver(Held)
        /// Answer the call of the screen's button.
        case answerScreen(reachable: Bool)
        /// Tell the person that this server does not answer.
        case unreachable(Int)
        /// Ask the person to try this server again or to open another one.
        case ask(failed: Int)
    }

    private struct Move {
        let to: Int
        let asker: Asker
        var loading = false
        var isWayBack = false
    }

    private(set) var current: Int
    private let count: Int
    private var moving: Move?
    /// The last link that could not be handed over at once (`to` nil = whichever screen comes next).
    private var held: (to: Int?, link: Held)?

    init(count: Int, current: Int) {
        self.count = count
        self.current = current
    }

    /// The server whose screen is being loaded now (nil while nothing is loaded or a server is only asked).
    var destination: Int? {
        moving?.loading == true ? moving?.to : nil
    }

    /// The button of the screen. nil = another move is running (or there is no such server).
    mutating func open(_ index: Int) -> [Action]? {
        guard moving == nil, index >= 0, index < count else { return nil }
        if index == current { return [.answerScreen(reachable: true)] }
        moving = Move(to: index, asker: .screen)
        return [.probe(index)]
    }

    /// The window's "try again" (`index` = the failed one, which may be the current one) or "open <other>".
    mutating func choose(_ index: Int) -> [Action] {
        guard moving == nil, index >= 0, index < count else { return [] }
        moving = Move(to: index, asker: .window)
        return [.probe(index)]
    }

    /// A link that opened the app, for the server `to` (nil = whatever screen is shown).
    mutating func link(to: Int?, _ link: Held) -> [Action] {
        if moving == nil {
            guard let to, to != current else { return [.deliver(link)] }
            held = (to, link)
            moving = Move(to: to, asker: .link)
            return [.probe(to)]
        }
        held = (to, link)
        return []
    }

    /// The answer of the server asked by `.probe`.
    mutating func probed(reachable: Bool) -> [Action] {
        guard var move = moving, !move.loading else { return [] }
        if reachable {
            move.loading = true
            moving = move
            return (move.asker == .screen ? [.answerScreen(reachable: true)] : []) + [.load(move.to)]
        }
        moving = nil
        dropHeld(for: move.to)
        let told: Action
        switch move.asker {
        case .screen: told = .answerScreen(reachable: false)
        case .link: told = .unreachable(move.to)
        case .window: told = .ask(failed: move.to)
        }
        return [told] + resume()
    }

    /// The end of the load started by `.load`.
    mutating func loaded(success: Bool) -> [Action] {
        guard let move = moving, move.loading else { return [] }
        moving = nil
        if success {
            current = move.to
            return [.remember(current)] + resume()
        }
        dropHeld(for: move.to)
        if move.isWayBack || move.to == current {
            held = nil
            return [.ask(failed: move.to)]
        }
        moving = Move(to: current, asker: .link, loading: true, isWayBack: true)
        return [.unreachable(move.to), .load(current)]
    }

    /// The answer of the server the app started from, asked beside its first load.
    mutating func startProbed(_ index: Int, reachable: Bool) -> [Action] {
        guard !reachable, count > 1, index == current, moving == nil else { return [] }
        return [.ask(failed: index)]
    }

    private mutating func dropHeld(for index: Int) {
        if held?.to == index { held = nil }
    }

    /// The link that waited while another move ran.
    private mutating func resume() -> [Action] {
        guard moving == nil, let waiting = held else { return [] }
        if let to = waiting.to, to != current {
            moving = Move(to: to, asker: .link)
            return [.probe(to)]
        }
        held = nil
        return [.deliver(waiting.link)]
    }
}
