// What to do today, picked from the rows of every book: the rows with a place in the one order (`rank`, from the top) that are due
// today or before, due within the next three days, or already being done. A standing row (one with a `permanent_key`, such as "waiting
// for a decision") only holds the rows under it and is never work of the day. No screen, no request.

import { PATH_SEPARATOR } from './yourTurnRow.js'
import { rowKey, wayOf } from './boardData.js'
import { tierResolver } from './tierId.js'

// A row due within this many days from today is one to do today.
const SOON_DAYS = 3
const DAY_MS = 86_400_000
const WORK_LEVELS = new Set(['task', 'subtask'])
const TODAY_STATES = new Set(['todo', 'doing'])

/** The day `days` after `day` (YYYY-MM-DD), by the calendar and not by the clock. */
export function addDays(day, days) {
  const [year, month, date] = day.split('-').map(Number)
  const moved = new Date(Date.UTC(year, month - 1, date) + days * DAY_MS)
  return moved.toISOString().slice(0, 10)
}

/** The earlier of the due day and the deadline: the day the row is to be finished by (null when it has neither). */
export function finishDay(item) {
  const days = [item.due, item.deadline].filter(Boolean)
  return days.length > 0 ? days.sort()[0] : null
}

const FAR_DAY = '9999-12-31'

/**
 * @param {import('./boardData.js').Book[]} books
 * @param {string} today the day on the backend's machine, YYYY-MM-DD
 * @returns {{ key: string, item: import('./boardData.js').Item, way: string, due: string | null, tier: import('./tierId.js').Tier | null }[]} the rows to do today, the first to do first
 */
export function pickToday(books, today) {
  const limit = addDays(today, SOON_DAYS)
  const picked = []
  for (const book of books) {
    const byId = new Map(book.items.map((item) => [item.id, item]))
    const tierOf = tierResolver(book.items)
    for (const item of book.items) {
      if (!WORK_LEVELS.has(item.level) || !TODAY_STATES.has(item.state) || item.rank === null || item.rank === undefined) continue
      if (item.permanent_key) continue
      const due = finishDay(item)
      if (item.state !== 'doing' && !(due && due <= limit)) continue
      picked.push({ key: rowKey(item), item, way: wayOf(item, byId).join(PATH_SEPARATOR), due, tier: tierOf(item) })
    }
  }
  // The place in a book's own order first; the books are put together by it, a tie by the nearer day, then by the book.
  return picked.sort((a, b) => a.item.rank - b.item.rank
    || (a.due || FAR_DAY).localeCompare(b.due || FAR_DAY)
    || a.item.book.localeCompare(b.item.book)
    || a.item.id - b.item.id)
}
