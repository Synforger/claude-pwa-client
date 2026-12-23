// The shell loads the PWA from the backend, so a change to the screens needs no rebuild of the app.
// The backend's address is personal, so it comes from the environment instead of this file.
//
//   CPC_SHELL_SERVERS         the backends the app switches between, as JSON:
//                             [{"name": "<shown on the button>", "url": "https://<host>.<tailnet>.ts.net"}, …]
//                             The first one is the primary (widgets, Siri, the device link).
//   CPC_SHELL_SERVER_URL      one backend, when CPC_SHELL_SERVERS is not set (e.g. https://<host>.<tailnet>.ts.net)

// The list of CPC_SHELL_SERVERS (null when it is not set). A wrong value stops the build here.
function serversOf(text) {
  if (!text) return null;
  const list = JSON.parse(text);
  if (!Array.isArray(list) || list.length === 0) throw new Error('CPC_SHELL_SERVERS must be a JSON array of {name, url}');
  return list.map((entry) => {
    const name = typeof entry?.name === 'string' ? entry.name.trim() : '';
    const url = typeof entry?.url === 'string' ? entry.url : '';
    if (!name || !/^https?:\/\//.test(url)) throw new Error('CPC_SHELL_SERVERS: each entry needs a name and an http(s) url');
    return { name, url: new URL(url).href.replace(/\/$/, '') };
  });
}

const servers = serversOf(process.env.CPC_SHELL_SERVERS);
const serverUrl = servers ? servers[0].url : process.env.CPC_SHELL_SERVER_URL;

module.exports = {
  appId: 'com.local.claudepwaclient',
  appName: 'Claude PWA',
  webDir: 'www',
  ...(serverUrl ? { server: { url: serverUrl } } : {}),
  // with a list: the hosts the app may move to inside its own web view (ServersPlugin), and their names
  ...(servers
    ? {
        server: { url: serverUrl, allowNavigation: servers.map((server) => new URL(server.url).hostname) },
        plugins: { Servers: { list: servers } },
      }
    : {}),
};
