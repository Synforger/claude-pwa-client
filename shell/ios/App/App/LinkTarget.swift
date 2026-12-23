import Foundation

/// Where a URL that opened the app goes (no state, no screen): a tab or a Deck link on the screen of one of the
/// servers, or a page of another machine in the default browser. `AppLinkPlugin` does what is answered.
///
///   claudepwa://open?ses=<sid>[&call=1]        the home screen widget and Siri: a tab of the primary server
///   claudepwa://open?deck=<kind>&..&host=<h>   a Deck link: the server of `host`, else the browser
enum LinkTarget: Equatable {
    /// `server` nil = whatever screen is shown (the app does not know its servers, or the link names no host).
    case session(sid: String, call: Bool, server: Int?)
    case deck([String: String], server: Int?)
    case browser(URL)

    static let scheme = "claudepwa"

    /// nil for a URL of another scheme or shape (other routes are left alone).
    static func of(_ url: URL, servers: ServerList) -> LinkTarget? {
        guard url.scheme == scheme, url.host == "open",
              let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems else { return nil }
        if let sid = items.first(where: { $0.name == "ses" })?.value, !sid.isEmpty {
            let call = items.contains { $0.name == "call" && $0.value == "1" }
            return .session(sid: sid, call: call, server: servers.servers.isEmpty ? nil : 0)
        }
        guard let deck = items.first(where: { $0.name == "deck" })?.value, !deck.isEmpty else { return nil }
        let rest = items.filter { $0.name != "host" }
        let rawHost = items.first(where: { $0.name == "host" })?.value ?? ""
        if rawHost.isEmpty {
            return .deck(queryDictionary(rest), server: nil)
        }
        // a host that is not the name of a machine opens nothing
        guard let machine = URL(string: "https://\(rawHost)"), machine.path.isEmpty, machine.query == nil,
              machine.fragment == nil, machine.user == nil,
              let authority = ServerList.authority(of: machine) else { return nil }
        if let index = servers.index(authority: authority) {
            return .deck(queryDictionary(rest), server: index)
        }
        var page = URLComponents()
        page.scheme = "https"
        page.host = machine.host
        page.port = machine.port
        page.path = "/"
        // `+` and the separators are encoded too (queryItems would leave `+`, which the other screen reads as a space)
        page.percentEncodedQuery = rest.map { "\(encoded($0.name))=\(encoded($0.value ?? ""))" }.joined(separator: "&")
        return page.url.map { .browser($0) }
    }

    private static let queryValueAllowed = CharacterSet.urlQueryAllowed.subtracting(CharacterSet(charactersIn: "+&=#"))

    private static func encoded(_ text: String) -> String {
        text.addingPercentEncoding(withAllowedCharacters: queryValueAllowed) ?? ""
    }

    /// The first of two items of one name wins.
    private static func queryDictionary(_ items: [URLQueryItem]) -> [String: String] {
        var query: [String: String] = [:]
        for item in items where query[item.name] == nil { query[item.name] = item.value ?? "" }
        return query
    }
}
