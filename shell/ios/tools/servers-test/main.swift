import Foundation

// The cases of the server switch that can be decided without a phone. Run by run.sh.

var failures = 0
var checks = 0

func expect<T: Equatable>(_ actual: T, _ wanted: T, _ what: String) {
    checks += 1
    if actual != wanted {
        failures += 1
        print("FAIL \(what): got \(actual), wanted \(wanted)")
    }
}

/// The actions as words, so a whole answer is compared at once (a link hands over its own name).
func words(_ actions: [ServerMoves<String>.Action]) -> [String] {
    actions.map { action in
        switch action {
        case .probe(let index): return "probe \(index)"
        case .load(let index): return "load \(index)"
        case .remember(let index): return "remember \(index)"
        case .deliver(let link): return "deliver \(link)"
        case .answerScreen(let reachable): return "answer \(reachable)"
        case .unreachable(let index): return "unreachable \(index)"
        case .ask(let failed): return "ask \(failed)"
        case .askScreen(let index): return "leave \(index.map(String.init) ?? "none")"
        }
    }
}

func url(_ text: String) -> URL { URL(string: text)! }

let first = Server(name: "A", url: url("https://a.example.ts.net"))
let second = Server(name: "B", url: url("https://b.example.ts.net:8443"))
let two = ServerList([first, second])

// --- the list of servers ---
let listed = ServerList(config: ["server": ["url": "https://a.example.ts.net"], "plugins": ["Servers": ["list": [
    ["name": "A", "url": "https://a.example.ts.net"], ["name": "B", "url": "https://b.example.ts.net:8443"]]]]])
expect(listed, two, "the list of the build")
expect(ServerList(config: ["server": ["url": "https://a.example.ts.net"]]).servers.map(\.url), [first.url],
       "a build with one address has one server")
expect(ServerList(config: [:]).servers, [], "a build with no address has none")
expect(two.startIndex(remembered: nil), 0, "nothing remembered starts from the primary")
expect(two.startIndex(remembered: second.url.absoluteString), 1, "the server shown last is started from")
expect(two.startIndex(remembered: "https://gone.example.ts.net"), 0, "a server no longer listed is not started from")
expect(ServerList.healthURL(of: second)?.absoluteString, "https://b.example.ts.net:8443/healthz", "the address asked")
expect(ServerList.isAnswer(status: 200), true, "200 answers")
expect(ServerList.isAnswer(status: 502), false, "a proxy without its backend does not answer")
expect(ServerList.isAnswer(status: nil), false, "no connection does not answer")

// --- the button ---
var moves = ServerMoves<String>(count: 2, current: 0)
expect(words(moves.open(1)!), ["probe 1"], "the button asks the server first")
expect(moves.destination, nil, "nothing is loaded while the server is asked")
expect(moves.open(1) == nil, true, "a second press while moving is refused")
expect(words(moves.probed(reachable: true, screenListens: false)), ["answer true", "load 1"], "an answer loads the screen")
expect(moves.destination, 1, "the destination counts as the screen while it loads")
expect(words(moves.loaded(success: true)), ["remember 1"], "a loaded screen is remembered")
expect(moves.current, 1, "the screen is on the destination")

moves = ServerMoves(count: 2, current: 0)
_ = moves.open(1)
expect(words(moves.probed(reachable: false, screenListens: false)), ["answer false"], "no answer: nothing is loaded and the button is told")
expect(moves.current, 0, "no answer keeps the screen")

moves = ServerMoves(count: 2, current: 0)
_ = moves.open(1)
_ = moves.probed(reachable: true, screenListens: false)
expect(words(moves.loaded(success: false)), ["unreachable 1", "load 0"], "a failed load goes back")
expect(words(moves.loaded(success: true)), ["remember 0"], "the way back ends on the server it came from")

moves = ServerMoves(count: 2, current: 0)
_ = moves.open(1)
_ = moves.probed(reachable: true, screenListens: false)
_ = moves.loaded(success: false)
expect(words(moves.loaded(success: false)), ["ask 0"], "a failed way back asks the person")

// --- the server started from does not answer ---
moves = ServerMoves(count: 2, current: 1)
expect(words(moves.startProbed(1, reachable: false)), ["ask 1"], "the person is asked")
expect(words(moves.startProbed(1, reachable: true)), [], "an answer asks nothing")
expect(words(moves.choose(1)), ["probe 1"], "try again asks the same server")
expect(words(moves.probed(reachable: false, screenListens: false)), ["ask 1"], "still no answer asks again")
_ = moves.choose(1)
expect(words(moves.probed(reachable: true, screenListens: false)), ["load 1"], "an answer loads it again")
expect(words(moves.loaded(success: true)), ["remember 1"], "and it stays")
expect(words(moves.choose(0)), ["probe 0"], "the other server can be chosen")
var alone = ServerMoves<String>(count: 1, current: 0)
expect(words(alone.startProbed(0, reachable: false)), [], "an app with one server asks nothing")

// --- links ---
moves = ServerMoves(count: 2, current: 0)
expect(words(moves.link(to: 0, "tab", screenListens: false)), ["deliver tab"], "a link for the screen shown is handed over at once")
expect(words(moves.link(to: nil, "deck", screenListens: false)), ["deliver deck"], "a link with no server goes to the screen shown")

moves = ServerMoves(count: 2, current: 1)
expect(words(moves.link(to: 0, "tab", screenListens: false)), ["probe 0"], "a link for another server moves first")
expect(words(moves.probed(reachable: true, screenListens: false)), ["load 0"], "the link is not handed to the screen left")
expect(words(moves.loaded(success: true)), ["remember 0", "deliver tab"], "it is handed to the new screen")

moves = ServerMoves(count: 2, current: 1)
_ = moves.link(to: 0, "tab", screenListens: false)
expect(words(moves.probed(reachable: false, screenListens: false)), ["unreachable 0"], "no answer tells the person and drops the link")
expect(words(moves.link(to: 1, "other", screenListens: false)), ["deliver other"], "the screen left still takes its own links")

moves = ServerMoves(count: 2, current: 1)
_ = moves.link(to: 0, "tab", screenListens: false)
_ = moves.probed(reachable: true, screenListens: false)
expect(words(moves.loaded(success: false)), ["unreachable 0", "load 1"], "a failed load for a link goes back")
expect(words(moves.loaded(success: true)), ["remember 1"], "and the link is not handed to the wrong machine")

moves = ServerMoves(count: 2, current: 0)
_ = moves.open(1)
expect(words(moves.link(to: 0, "tab", screenListens: false)), [], "a link during a move waits")
_ = moves.probed(reachable: true, screenListens: false)
expect(words(moves.loaded(success: true)), ["remember 1", "probe 0"], "then moves to its own server")

// --- a link while the screen listens: it is asked first ---
moves = ServerMoves(count: 3, current: 1)
expect(words(moves.link(to: 0, "tab", screenListens: true)), ["leave 0"], "the screen is asked before the move")
expect(moves.destination, nil, "nothing is loaded while the screen is asked")
expect(words(moves.open(0)!), ["probe 0"], "leave: the server is asked")
expect(words(moves.probed(reachable: true, screenListens: true)), ["answer true", "load 0"], "and its screen loaded")
expect(words(moves.loaded(success: true)), ["remember 0", "deliver tab"], "the link is handed to the new screen")

moves = ServerMoves(count: 3, current: 1)
_ = moves.link(to: 0, "tab", screenListens: true)
moves.stay()
expect(words(moves.open(0)!), ["probe 0"], "after stay the button still moves")
_ = moves.probed(reachable: true, screenListens: true)
expect(words(moves.loaded(success: true)), ["remember 0"], "stay: the link is gone")

moves = ServerMoves(count: 3, current: 1)
expect(words(moves.link(to: 0, "tab", screenListens: false)), ["probe 0"], "a screen that cannot be asked moves at once")

moves = ServerMoves(count: 3, current: 1)
_ = moves.link(to: 0, "first", screenListens: true)
expect(words(moves.link(to: 2, "second", screenListens: true)), ["leave 2"], "a later link asks for its own server")
_ = moves.open(2)
_ = moves.probed(reachable: true, screenListens: true)
expect(words(moves.loaded(success: true)), ["remember 2", "deliver second"], "only the later link is handed over")

moves = ServerMoves(count: 3, current: 1)
_ = moves.link(to: 0, "tab", screenListens: true)
expect(words(moves.link(to: 1, "here", screenListens: true)), ["leave none", "deliver here"],
       "a later link for the screen shown takes the question back and is handed over")
expect(words(moves.open(1)!), ["answer true"], "and nothing is left to move for")

moves = ServerMoves(count: 3, current: 1)
_ = moves.link(to: 0, "tab", screenListens: true)
_ = moves.open(0)
expect(words(moves.probed(reachable: false, screenListens: true)), ["answer false", "unreachable 0"],
       "no answer after leave: told in the app's window")
expect(words(moves.link(to: 1, "other", screenListens: true)), ["deliver other"], "and the link is dropped")

moves = ServerMoves(count: 3, current: 1)
_ = moves.link(to: 0, "tab", screenListens: true)
expect(words(moves.open(2)!), ["probe 2"], "the button for another server than the link's")
_ = moves.probed(reachable: true, screenListens: true)
expect(words(moves.loaded(success: true)), ["remember 2"], "drops the link left without a question")

moves = ServerMoves(count: 3, current: 0)
_ = moves.open(2)
_ = moves.link(to: 1, "tab", screenListens: true)
expect(words(moves.probed(reachable: false, screenListens: true)), ["answer false", "leave 1"],
       "a link that waited for a failed button asks the screen that stayed")

// --- where a URL that opened the app goes ---
func target(_ text: String, _ servers: ServerList = two) -> LinkTarget? { LinkTarget.of(url(text), servers: servers) }

expect(target("claudepwa://open?ses=s1"), .session(sid: "s1", call: false, server: 0),
       "the widget opens a tab of the primary")
expect(target("claudepwa://open?ses=s1&call=1"), .session(sid: "s1", call: true, server: 0),
       "Siri's call goes to the primary")
expect(target("claudepwa://open?deck=item&id=3&host=b.example.ts.net%3A8443"),
       .deck(["deck": "item", "id": "3"], server: 1), "a Deck link of a listed host goes to that server")
expect(target("claudepwa://open?deck=talk&title=a%2Bb&host=c.example.ts.net"),
       .browser(url("https://c.example.ts.net/?deck=talk&title=a%2Bb")), "an unlisted host goes to the browser")
expect(target("claudepwa://open?deck=your-turn"), .deck(["deck": "your-turn"], server: nil),
       "a Deck link with no host opens on the screen shown")
expect(target("claudepwa://open?deck=item&host=c.example.ts.net%2Fpath"), nil, "a broken host opens nothing")
expect(target("https://open?ses=s1"), nil, "another scheme is left alone")

// --- where a page the screen opens goes ---
let shown = [first.url]
expect(PageRoute.leavesApp(url("https://a.example.ts.net/?x=1"), screens: shown), false, "the screen's own page stays")
expect(PageRoute.leavesApp(second.url, screens: shown), true, "another listed server is outside")
expect(PageRoute.opensInDefaultBrowser(second.url, screens: shown), true, "and opens in the default browser")
expect(PageRoute.leavesApp(second.url, screens: [first.url, second.url]), false, "the server being loaded is inside")
expect(PageRoute.leavesApp(url("https://b.example.ts.net:8443/"), screens: [second.url]), false,
       "after a move its own reload stays")
expect(PageRoute.leavesApp(url("https://a.example.ts.net/file/raw?path=a.png"), screens: shown), true,
       "the file door leaves the screen")
expect(PageRoute.opensInDefaultBrowser(url("https://a.example.ts.net/file/open?path=a.html"), screens: shown), true,
       "an HTML file opens in the default browser")
expect(PageRoute.opensInDefaultBrowser(url("https://a.example.ts.net/file/open?path=a.png"), screens: shown), false,
       "a picture opens in the sheet")

// --- the watch of the screen's loads ---
testNavigationWatch()

print("\(checks - failures)/\(checks) passed")
exit(failures == 0 ? 0 : 1)
