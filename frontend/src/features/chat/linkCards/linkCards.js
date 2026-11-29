// Picks, from the Markdown tree of a reply, the links shown as cards under its bubble. Used by LinkCards.jsx. Only the
// text of the reply is read here; what a linked page says of itself is added by LinkCard.jsx.
import { visit } from 'unist-util-visit'

export const LINK_CARD_LIMIT = 5

// Addresses of this machine and of the tailnet stay as links in the text (a card marks a page outside).
const OWN_HOSTS = new Set(['localhost', '127.0.0.1'])
const TAILNET_SUFFIX = '.ts.net'
const IMAGE_URL_PATH = /\.(png|jpe?g|gif|webp|svg|avif|bmp|ico|heic|tiff?)$/i

// The parsed URL of a link that gets a card; null for the rest (not a web page, this machine or the tailnet, a
// picture).
function cardTarget(url) {
  let target
  try { target = new URL(url) } catch { return null }
  if (target.protocol !== 'http:' && target.protocol !== 'https:') return null
  const host = target.hostname.replace(/\.$/, '')
  if (OWN_HOSTS.has(host) || host.endsWith(TAILNET_SUFFIX)) return null
  if (IMAGE_URL_PATH.test(target.pathname)) return null
  return target
}

// The text of a link. A bare URL in the text has none.
function linkText(link, url) {
  const parts = []
  visit(link, (node) => {
    if (node.type === 'text' || node.type === 'inlineCode') parts.push(node.value)
    else if (node.type === 'image') parts.push(node.alt || '')
  })
  const text = parts.join('').trim()
  // A URL written as `www.…` gets `http://` in its target only.
  return text === url || `http://${text}` === url ? '' : text
}

function readablePath(pathname) {
  if (pathname === '/') return ''
  try { return decodeURI(pathname) } catch { return pathname }
}

/**
 * `{ cards, moreCount }` from the tree of a reply. `cards` are at most LINK_CARD_LIMIT, in the order written, each
 * `{ url, title, domain }` (`title` is the text of the link, else the path of the URL, else empty). One URL, one card.
 * `moreCount` is how many are left out by the limit.
 */
export function linkCards(tree) {
  const definitions = new Map()
  visit(tree, 'definition', (node) => { definitions.set(node.identifier, node.url) })
  const byUrl = new Map()
  visit(tree, ['link', 'linkReference'], (node) => {
    const url = node.type === 'link' ? node.url : definitions.get(node.identifier)
    const target = url && cardTarget(url)
    if (!target) return
    const text = linkText(node, url)
    const found = byUrl.get(target.href)
    if (found) {
      found.text ||= text
      return
    }
    byUrl.set(target.href, { target, text })
  })
  const all = [...byUrl.values()]
  return {
    cards: all.slice(0, LINK_CARD_LIMIT).map(({ target, text }) => ({
      url: target.href,
      title: text || readablePath(target.pathname),
      domain: target.hostname,
    })),
    moreCount: Math.max(0, all.length - LINK_CARD_LIMIT),
  }
}
