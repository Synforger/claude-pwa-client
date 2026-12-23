import Foundation

/// The backends the app can show, and the calculations about them (no state, no screen, no network). The build writes
/// them into capacitor.config.json (`shell/capacitor.config.js`); `ServersPlugin` reads that file and asks here.

/// One backend: the name the screen shows and the address its screen is loaded from.
struct Server: Equatable {
    let name: String
    let url: URL
}

struct ServerList: Equatable {
    /// The first one is the primary: what the widgets, Siri, the screen broadcast and the device link talk to.
    let servers: [Server]

    init(_ servers: [Server]) {
        self.servers = servers
    }

    /// From the content of capacitor.config.json: `plugins.Servers.list`, else `server.url` alone, else empty.
    init(config: [String: Any]) {
        let plugin = (config["plugins"] as? [String: Any])?["Servers"] as? [String: Any]
        let listed = (plugin?["list"] as? [[String: Any]] ?? []).compactMap { entry -> Server? in
            guard let name = entry["name"] as? String, let raw = entry["url"] as? String, let url = URL(string: raw),
                  Self.authority(of: url) != nil else { return nil }
            return Server(name: name, url: url)
        }
        if !listed.isEmpty {
            self.init(listed)
            return
        }
        guard let raw = (config["server"] as? [String: Any])?["url"] as? String, let url = URL(string: raw),
              let host = Self.authority(of: url) else {
            self.init([])
            return
        }
        self.init([Server(name: host, url: url)])
    }

    /// What tells one machine from another: the lowercased host, and the port unless it is the scheme's own
    /// (`name.ts.net` and `name.ts.net:8443`).
    static func authority(of url: URL) -> String? {
        guard let host = url.host?.lowercased(), !host.isEmpty else { return nil }
        let defaultPort = url.scheme?.lowercased() == "https" ? 443 : 80
        guard let port = url.port, port != defaultPort else { return host }
        return "\(host):\(port)"
    }

    func index(authority: String) -> Int? {
        servers.firstIndex { Self.authority(of: $0.url) == authority }
    }

    /// The server to start from: the one remembered (its address) while it is still listed, else the primary.
    func startIndex(remembered: String?) -> Int {
        guard let remembered, let url = URL(string: remembered), let authority = Self.authority(of: url) else { return 0 }
        return index(authority: authority) ?? 0
    }

    /// The address asked before a screen is loaded from a server.
    static func healthURL(of server: Server) -> URL? {
        guard var parts = URLComponents(url: server.url, resolvingAgainstBaseURL: false) else { return nil }
        parts.path = "/healthz"
        parts.query = nil
        parts.fragment = nil
        return parts.url
    }

    /// Only 200 counts as an answer: a proxy in front of a stopped backend answers too (502 and the like).
    static func isAnswer(status: Int?) -> Bool {
        status == 200
    }
}
