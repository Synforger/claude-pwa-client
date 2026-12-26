// The picture of "your turn" the screen keeps, and the pure steps that change it: merge a read of some books, move an
// answered row, take a confirmed row out. No screen and no network here.
//
// The shape is the one of `GET /deck/operator/your-turn` (contracts/_generated/http-endpoints.ts):
// `{open, answered, proposals}`. `open` and `answered` are lists of `{item, path}` where `path` is the goal, project and task above a subtask.
// An `open` entry also holds `order_key`: the key the backend puts the rows of every book in the one order of what to do by.
// The screen sorts the open rows by it, so rows read from different books at different times stand where the backend would put them.
// `proposals` are what the tabs put forward: bundles, each `{id, book, name, tab, reason, created_at, entries}` (see proposalData.js).

/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorYourTurnResponse} YourTurnResponse */
/** @typedef {YourTurnResponse['open'][number]} Entry */
/** @typedef {YourTurnResponse['proposals'][number]} Bundle */
/** @typedef {{ item: object, event_id: number, at: string, writer_id: string }} News a row the operator asked for that someone else did, not yet marked seen */
/** @typedef {{ open: Entry[], answered: Entry[], proposals: Bundle[], news: News[] }} YourTurn */
/** @typedef {{ machines: string[], down: Record<string, { reason: string, last_seen: string | null }> }} Peers what the answer says of the other machines */

/** @type {YourTurn} */
export const EMPTY_TURN = Object.freeze({ open: [], answered: [], proposals: [], news: [] })

export const QUESTION = 'question'
export const DO = 'do'
export const REVIEW = 'review'

/** What a row of `open` asks of the operator: the backend says (`kind`); a row of a machine that does not say is a question (before the dos, every row that waited for the operator was one). */
export const kindOf = (entry) => (entry.kind === DO ? DO : QUESTION)

const entryKey = (entry) => `${entry.item.machine || ''}:${entry.item.book}:${entry.item.id}`
// The rows the operator answers are this machine's: a row of another machine is read here and never answered here.
const sameRow = (entry, book, id) => !entry.item.machine && entry.item.book === book && entry.item.id === id

/** Two keys part by part: numbers as numbers, texts by their characters (as the backend compares them). */
const compareKeys = (a, b) => {
  for (let at = 0; at < Math.min(a.length, b.length); at += 1) {
    if (a[at] !== b[at]) return a[at] < b[at] ? -1 : 1
  }
  return a.length - b.length
}
const byOrderKey = (a, b) => compareKeys(a.order_key, b.order_key)

const newestFirst = (a, b) => (b.item.updated_at || '').localeCompare(a.item.updated_at || '')

const readable = (list) => (Array.isArray(list) ? list.filter((entry) => entry && entry.item && Array.isArray(entry.path)) : [])
const readableOpen = (list) => readable(list).filter((entry) => Array.isArray(entry.order_key))
const readableNews = (list) => (Array.isArray(list) ? list.filter((line) => line && line.item && typeof line.item.book === 'string' && Number.isInteger(line.event_id)) : [])
const newsKey = (line) => `${line.item.machine || ''}:${line.item.book}:${line.event_id}`
const readableProposals = (list) => (Array.isArray(list) ? list.filter((bundle) => bundle && typeof bundle.book === 'string' && Array.isArray(bundle.entries)) : [])
const oldestFirst = (a, b) => (a.created_at || '').localeCompare(b.created_at || '') || (a.machine || '').localeCompare(b.machine || '') || a.book.localeCompare(b.book)

/**
 * The other machines an answer names (`peer_machines`) and the ones that gave no picture (`peer_down`, by machine). A machine that keeps a book this one reads
 * as its own (`unreachable_books`: the book of a `peer:` declaration, which the doors left out because the machine did not answer) is told the same way, by the
 * line of that machine, unless `peer_down` already says it. A malformed answer has none.
 */
export function peersOf(response) {
  const machines = Array.isArray(response.peer_machines) ? response.peer_machines.filter((name) => typeof name === 'string') : []
  const reported = response.peer_down && typeof response.peer_down === 'object' && !Array.isArray(response.peer_down) ? response.peer_down : {}
  const down = Object.fromEntries(Object.entries(reported).filter(([, why]) => why && typeof why.reason === 'string'))
  const books = Array.isArray(response.unreachable_books) ? response.unreachable_books : []
  for (const found of books) {
    if (found && typeof found.machine === 'string' && typeof found.why === 'string' && !(found.machine in down)) {
      down[found.machine] = { reason: found.why, last_seen: typeof found.last_seen === 'string' ? found.last_seen : null }
    }
  }
  return { machines, down }
}

/** The kind of each book of this machine an answer names (`book_kinds`: `company` or `personal`); an answer without them (an older backend) leaves what was known. */
export function kindsOf(response, known = {}) {
  const given = response.book_kinds
  if (!given || typeof given !== 'object' || Array.isArray(given)) return known
  return Object.fromEntries(Object.entries(given).filter(([, kind]) => kind === 'company' || kind === 'personal'))
}

/** The books whose revision differs from the one last read (all books of `revisions` when nothing was read yet). */
export function booksToRead(revisions, readRevisions) {
  return Object.keys(revisions).filter((book) => revisions[book] !== readRevisions[book])
}

/**
 * Put a read into the picture. `books` is the list that was asked for, or null when every book was: the rows of those
 * books are replaced by the ones read, and the rows of the other books stay as they were.
 * @param {YourTurn} turn
 * @param {string[] | null} books
 * @param {YourTurnResponse} response
 * @returns {YourTurn}
 */
export function mergeRead(turn, books, response) {
  // The rows and the proposals of other machines are read again with every answer, so none of them is kept.
  const keep = (list) => (books === null ? [] : list.filter((entry) => !entry.item.machine && !books.includes(entry.item.book)))
  const keepBundles = (list) => (books === null ? [] : list.filter((bundle) => !bundle.machine && !books.includes(bundle.book)))
  const open = [...keep(turn.open), ...readableOpen(response.open)].sort(byOrderKey)
  const answered = [...keep(turn.answered), ...readable(response.answered)].sort(newestFirst)
  const proposals = [...keepBundles(turn.proposals), ...readableProposals(response.proposals)].sort(oldestFirst)
  const news = [...keep(turn.news), ...readableNews(response.news)].sort((a, b) => (b.at || '').localeCompare(a.at || ''))
  return { open, answered, proposals, news }
}

/**
 * The operator answered a row: it leaves `open` at once and stands first under `answered` with its answer, which is
 * what the backend says too, so the next read of the book agrees.
 */
export function moveToAnswered(turn, item) {
  const found = turn.open.find((entry) => sameRow(entry, item.book, item.id))
  if (!found) return turn
  return {
    ...turn,
    open: turn.open.filter((entry) => entry !== found),
    answered: [{ item, path: found.path }, ...turn.answered.filter((entry) => !sameRow(entry, item.book, item.id))],
  }
}

/** The operator did a `do` (pressed "did it"): its row leaves `open` at once and does not stand among the answered (it answered nothing). */
export function takeDone(turn, item) {
  const found = turn.open.find((entry) => sameRow(entry, item.book, item.id))
  return found ? { ...turn, open: turn.open.filter((entry) => entry !== found) } : turn
}

/** The operator marked the news of `lines` (`{book, eventId}`) seen: they leave the picture at once. */
export function takeNews(turn, lines) {
  const gone = new Set(lines.map(({ book, eventId }) => `:${book}:${eventId}`))
  return { ...turn, news: turn.news.filter((line) => line.item.machine || !gone.has(newsKey(line))) }
}

export { entryKey, newsKey }
