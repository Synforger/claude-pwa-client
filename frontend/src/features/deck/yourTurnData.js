// The picture of "your turn" the screen keeps, and the pure steps that change it: merge a read of some books, move an
// answered row, take a confirmed row out. No screen and no network here.
//
// The shape is the one of `GET /deck/operator/your-turn` (contracts/_generated/http-endpoints.ts):
// `{open, answered, provisional}`, each a list of `{item, path}` where `path` is the goal, project and task above a subtask.
// An `open` entry also holds `order_key`: the key the backend puts the rows of every book in the one order of what to do by.
// The screen sorts the open rows by it, so rows read from different books at different times stand where the backend would put them.

/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorYourTurnResponse} YourTurnResponse */
/** @typedef {YourTurnResponse['open'][number]} Entry */
/** @typedef {{ open: Entry[], answered: Entry[], provisional: Entry[] }} YourTurn */

/** @type {YourTurn} */
export const EMPTY_TURN = Object.freeze({ open: [], answered: [], provisional: [] })

const entryKey = (entry) => `${entry.item.book}:${entry.item.id}`
const sameRow = (entry, book, id) => entry.item.book === book && entry.item.id === id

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
  const keep = (list) => (books === null ? [] : list.filter((entry) => !books.includes(entry.item.book)))
  const open = [...keep(turn.open), ...readableOpen(response.open)].sort(byOrderKey)
  const answered = [...keep(turn.answered), ...readable(response.answered)].sort(newestFirst)
  const provisional = [...keep(turn.provisional), ...readable(response.provisional)]
    .sort((a, b) => a.item.book.localeCompare(b.item.book) || a.item.id - b.item.id)
  return { open, answered, provisional }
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

/** The operator confirmed a provisional row: it is no longer one. (When it is the operator's own, the next read puts it in `open`.) */
export function takeConfirmed(turn, item) {
  return { ...turn, provisional: turn.provisional.filter((entry) => !sameRow(entry, item.book, item.id)) }
}

export { entryKey }
