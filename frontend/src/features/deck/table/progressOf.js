// How far a PJ or a task has come, as the table says it. A PJ carries what Deck worked out from the rows under it (`progress` and `derived_state` of the row, the backend's rules/derived_progress.py);
// a task says how many of its requests are done out of all of them, which Deck does not work out. A theme has no state and no progress (it says how many rows under it are open and late), a row that
// carries nothing keeps its own state (a book of a machine that does not send them). No screen, no request.

import { isClosed } from '../boardData.js'

const DERIVED_LEVELS = new Set(['project'])

/**
 * The progress of a row: the one Deck gave a PJ, the count of its requests (a cancelled one out of the whole) for a task, null for any other row.
 * @param {import('../boardData.js').Item} item
 * @param {Map<number | null, import('../boardData.js').Item[]>} requestsOf the requests of each task (by the id of the task)
 * @returns {{ done: number, total: number, doing: number, waiting: number, review: number, todo: number, estimate_pct: number | null, actual_pct: number | null } | null}
 */
export function progressOf(item, requestsOf) {
  if (DERIVED_LEVELS.has(item.level)) return item.progress ?? null
  if (item.level !== 'task') return null
  const requests = (requestsOf.get(item.id) || []).filter((row) => row.state !== 'cancelled')
  const count = (...states) => requests.filter((row) => states.includes(row.state)).length
  return { done: count('done'), total: requests.length, doing: count('doing'), waiting: count('waiting'), review: count('review'), todo: count('todo', 'someday', 'provisional'), estimate_pct: null, actual_pct: null }
}

/**
 * The state a row shows: what Deck derived for a PJ that is open (`todo`, `doing`, `done_ready`), else the row's own state.
 * @returns {string} a state of a row, or `done_ready`
 */
export function shownStateOf(item) {
  if (isClosed(item) || !DERIVED_LEVELS.has(item.level)) return item.state
  return item.derived_state ?? item.state
}
