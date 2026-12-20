// A small web server standing in for a site outside the client: it answers a picture or a page and keeps the Referer
// header of every request it gets. Used by scenarios/_regression/outside-referrer.spec.js and
// scenarios/_golden/link-card-row.spec.js.
import { createServer } from 'node:http'

// A name under .localhost reaches this machine without a name server, and the screen treats it as a site outside
// (only `localhost` and `127.0.0.1` themselves are this machine's own addresses to it).
const HOST = 'm.example.localhost'

/**
 * Starts the site on a free port of this machine. `picture` is the PNG answered to a path that ends in `.png`; any
 * other path answers a page: the HTML `pages` holds for it, else a page that says nothing of itself. A path of
 * `missing` answers 404. `host` is the name the site is addressed by (it must reach this machine). Returns
 * `{ url(path), requests, close() }`, where `requests` grows by `{ path, referer }` for each request (`referer` is
 * null without the header).
 */
export async function startOutsideSite(picture, { host = HOST, pages = {}, missing = [] } = {}) {
  const requests = []
  const server = createServer((request, response) => {
    requests.push({ path: request.url, referer: request.headers.referer ?? null })
    const isPicture = request.url.endsWith('.png')
    if (missing.includes(request.url)) {
      response.writeHead(404, { 'Cache-Control': 'no-store' })
      response.end()
      return
    }
    response.writeHead(200, {
      'Content-Type': isPicture ? 'image/png' : 'text/html; charset=utf-8',
      // each look at an address asks the site again
      'Cache-Control': 'no-store',
    })
    response.end(isPicture ? picture : pages[request.url] ?? '<!doctype html><title>outside</title><p>outside</p>')
  })
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve))
  const { port } = server.address()
  return {
    url: (path) => `http://${host}:${port}${path}`,
    requests,
    close: () => new Promise((resolve) => {
      server.closeAllConnections()
      server.close(resolve)
    }),
  }
}
