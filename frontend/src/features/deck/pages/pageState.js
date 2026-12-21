// Which page of Deck the screen is on: the page of the book (the top one), of a goal, of a project or of a milestone, or none while the screen shows the list it had. The page is also
// written in the address (`#deck/<kind>/<book>/<id>`, `#deck/book/<book>` for the book's own), so a reload or a link comes back to it. A task or a request has no page: it is a sheet over the
// page of its project (`openRowOnPage`). No request. Called by the rows, cards and bars that go to a page, and by `PageHost.jsx`.

import { createStore } from '../../../state/_store.js'
import { getSnapshot as getBoardSnapshot } from '../boardState.js'
import { openRow, openRowSheet } from '../sheetState.js'

export const PAGE_KINDS = Object.freeze(['book', 'goal', 'project', 'milestone'])
const HASH_PREFIX = '#deck/'

const store = createStore({ page: null }, { name: 'deck-page' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** @typedef {{ kind: 'book' | 'goal' | 'project' | 'milestone', book: string, id: number | null }} Page `id` is null for the page of a book */

/** The address of a page. */
export function hashOf(page) {
  const book = encodeURIComponent(page.book)
  return page.kind === 'book' ? `${HASH_PREFIX}book/${book}` : `${HASH_PREFIX}${page.kind}/${book}/${page.id}`
}

/** The page an address names, null for an address that names none (or a kind or an id that is not one). */
export function pageFromHash(hash) {
  if (typeof hash !== 'string' || !hash.startsWith(HASH_PREFIX)) return null
  const [kind, book, id] = hash.slice(HASH_PREFIX.length).split('/')
  if (!PAGE_KINDS.includes(kind) || !book) return null
  if (kind === 'book') return { kind, book: decodeURIComponent(book), id: null }
  return /^\d+$/.test(id ?? '') ? { kind, book: decodeURIComponent(book), id: Number(id) } : null
}

const samePage = (a, b) => a === b || (!!a && !!b && a.kind === b.kind && a.book === b.book && a.id === b.id)

function writeHash(page) {
  const next = page ? hashOf(page) : ''
  if (window.location.hash !== next) window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}${next}`)
}

/** Go to a page (the address follows). */
export function openPage({ kind, book, id = null }) {
  const page = { kind, book, id: kind === 'book' ? null : id }
  if (samePage(store.getSnapshot().page, page)) return
  store.setState({ page })
  writeHash(page)
}

/** Leave the page for the list the screen had. */
export function closePage() {
  store.setState({ page: null })
  writeHash(null)
}

/** The project a row is under (the row itself for a project), null for a row that has none among `items`. */
function projectOf(item, items) {
  const byId = new Map(items.map((row) => [row.id, row]))
  for (let row = item, guard = 0; row && guard < items.length + 1; row = byId.get(row.parent_id), guard += 1) if (row.level === 'project') return row
  return null
}

/**
 * Open a row where it is read: a goal, a project and a milestone as their page; a task or a request as its sheet over the page of the project it is under (a row with no project over it, and a
 * row of another machine, as `openRow` opens them).
 * @param {{ book: string, id: number, level: string, parent_id?: number | null, machine?: string | null }} item
 */
export function openRowOnPage(item) {
  if (item.machine) return openRow(item)
  if (item.level === 'goal' || item.level === 'project' || item.level === 'milestone') return openPage({ kind: item.level, book: item.book, id: item.id })
  const items = getBoardSnapshot().books.find((book) => book.name === item.book)?.items ?? []
  const project = projectOf(item, items)
  if (project) openPage({ kind: 'project', book: item.book, id: project.id })
  openRowSheet(item.book, item.id)
}

/** Follow the address: the page it names now, and each change of it afterwards. → the function that stops following. */
export function followHash() {
  const read = () => {
    const page = pageFromHash(window.location.hash)
    if (!samePage(store.getSnapshot().page, page)) store.setState({ page })
  }
  read()
  window.addEventListener('hashchange', read)
  return () => window.removeEventListener('hashchange', read)
}
