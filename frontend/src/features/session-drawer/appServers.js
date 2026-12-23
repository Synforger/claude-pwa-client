// The iPhone app's list of backends (plugin Servers of shell/ios/App/App/ServersPlugin.swift): the button of the tab
// list moves between them, and a call the app holds is named by its server. A browser, the home screen web app and an
// app without the plugin have none.

export function serversPlugin() {
  const cap = typeof window !== 'undefined' ? window.Capacitor : null
  if (!cap?.isNativePlatform?.() || !cap.isPluginAvailable?.('Servers')) return null
  return cap.Plugins?.Servers || null
}

// { servers: [{ name, url }], current } as the app says, or null (no plugin, or it could not say).
export async function listServers() {
  const plugin = serversPlugin()
  if (!plugin) return null
  return plugin.list().catch(() => null)
}

// The name of the server a URL belongs to; its host when the app lists none for it.
export async function serverNameOf(url) {
  const { host } = new URL(url)
  const listed = (await listServers())?.servers ?? []
  return listed.find((server) => new URL(server.url).host === host)?.name || host
}
