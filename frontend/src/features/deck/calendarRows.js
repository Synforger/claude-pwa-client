// The tasks the calendar seat shows beside its grid, the same set for today, the week and the month: the rows that have a due day or a
// deadline inside the days shown, and the rows being done (and, on today, the rows that are late). A standing row (one with a `permanent_key`), a cancelled row
// and a question of the operator (it is "your turn"'s, not a task of the days; only how many there are is counted) are left out. The
// rows come as one line for each book, in the list's order of what to do first, each with the titles of the rows above it. No screen, no request.

import { childrenByParent, isClosed, isHiddenProvisional } from './boardData.js'
import { byRankThenHand } from './rowOrder.js'
import { isYours, rowMatcher } from './rowScope.js'
import { MONTH, TODAY } from './seatState.js'
import { addDays } from './todayData.js'
import { tierResolver } from './tierId.js'

const WORK_LEVELS = new Set(['task', 'subtask'])
const MONDAY = 1
const WEEK_DAYS = 7

// With no room beside the grid the tasks stand under it, and only this many of them are written at first.
export const FIRST_ROWS = 5

/** @typedef {{ item: import('./boardData.js').Item, tier: import('./tierId.js').Tier | null, path: import('./boardData.js').Item[] }} CalendarRow
 *  `path` is the rows above it, the outermost first (none for a goal) */

const weekdayOf = (day) => {
  const [year, month, date] = day.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1, date)).getUTCDay()
}

/** The local day of a `Date`, as `YYYY-MM-DD`. */
export const dayKey = (date) => [date.getFullYear(), date.getMonth() + 1, date.getDate()].map((part, at) => String(part).padStart(at === 0 ? 4 : 2, '0')).join('-')

/**
 * The days a view of the calendar seat shows the tasks of.
 * @param {string} seat `today`, `week` or `month`
 * @param {string} day the first day the view shows (any day of the week or of the month), `YYYY-MM-DD`
 * @returns {{ from: string, to: string }} the first and the last day, both included: the day, its Monday-to-Sunday week, or its month
 */
export function shownRange(seat, day) {
  if (seat === TODAY) return { from: day, to: day }
  if (seat === MONTH) {
    const [year, month] = day.split('-').map(Number)
    const last = new Date(Date.UTC(year, month, 0)).getUTCDate()
    return { from: `${day.slice(0, 8)}01`, to: `${day.slice(0, 8)}${String(last).padStart(2, '0')}` }
  }
  const monday = addDays(day, -((weekdayOf(day) - MONDAY + WEEK_DAYS) % WEEK_DAYS))
  return { from: monday, to: addDays(monday, WEEK_DAYS - 1) }
}

const isWorkRow = (item) => !item.permanent_key && item.state !== 'cancelled'

/** Whether a row is a question of the operator: a subtask given to the operator, or one only a human can finish. */
export const isQuestion = (item) => item.level === 'subtask' && (isYours(item) || !!item.needs_human)

/** Whether a row can be on the calendar at all: not a standing row, not a cancelled one, not a question of the operator. */
export const isOnCalendar = (item) => isWorkRow(item) && !isQuestion(item)

/** Whether the due day or the deadline of a row falls in `range` (both ends included). */
export function hasDayIn(item, { from, to }) {
  return [item.due, item.deadline].some((day) => !!day && day >= from && day <= to)
}

/** Whether a row is late on `day`: it is not done, and its due day or its deadline is before `day`. */
export const isLateOn = (item, day) => item.state !== 'done' && [item.due, item.deadline].some((date) => !!date && date < day)

const reachesDays = (item, range, lateOn) => hasDayIn(item, range)
  || ((item.state === 'doing' || item.state === 'review') && WORK_LEVELS.has(item.level))
  || (!!lateOn && isLateOn(item, lateOn))

/**
 * Whether a row is one of the tasks of the days `range`: it has a day inside them, or it is a task or a subtask being done, or (with `lateOn`, the
 * day today is) it is late on that day.
 */
export const isListed = (item, range, lateOn = null) => isOnCalendar(item) && reachesDays(item, range, lateOn)

/** The places of the rows of a book in the order of the hand: the goals, and under each row its own, one after the other. */
function handPlaces(items) {
  const groups = childrenByParent(items)
  const places = new Map()
  const walk = (parentId) => {
    for (const item of groups.get(parentId) || []) {
      places.set(item.id, places.size)
      walk(item.id)
    }
  }
  walk(null)
  return places
}

/**
 * The rows of every book that are tasks of the days, one line for each book in the order of what to do first (the list's `byRankThenHand`; the rows with no
 * rank, as a goal or a project, after those that have one, in the order of the hand), each with the rows above it as its `path`.
 * @param {import('./boardData.js').Book[]} books
 * @param {{ range: { from: string, to: string }, tier: import('./tierId.js').Tier | null, lateOn?: string | null, showProvisional?: boolean }} view `tier`
 *   cuts the rows as the bar's choice of the tiers does; `lateOn` is the day the late rows are listed on (null for none); provisional rows
 *   are left out unless `showProvisional`
 * @returns {{ sections: { book: string, rows: CalendarRow[] }[], count: number, questionCount: number }} `count` is the rows listed; `questionCount` is
 *   the open questions of the operator that the days reach and are left out
 */
export function calendarRows(books, { range, tier, lateOn = null, showProvisional = false }) {
  let count = 0
  let questionCount = 0
  const sections = books.map((book) => {
    const tierOf = tierResolver(book.items)
    const cut = rowMatcher(tier, tierOf)
    const byId = new Map(book.items.map((item) => [item.id, item]))
    const places = handPlaces(book.items)
    const pathOf = (item) => {
      const path = []
      for (let above = byId.get(item.parent_id); above && !path.includes(above); above = byId.get(above.parent_id)) path.unshift(above)
      return path
    }
    const listed = []
    for (const item of book.items) {
      if (isHiddenProvisional(item, showProvisional) || (cut && !cut(item))) continue
      if (isWorkRow(item) && isQuestion(item) && !isClosed(item) && reachesDays(item, range, lateOn)) questionCount += 1
      if (!isListed(item, range, lateOn)) continue
      listed.push(item)
    }
    listed.sort((a, b) => byRankThenHand(a, b) || places.get(a.id) - places.get(b.id))
    count += listed.length
    return { book: book.name, rows: listed.map((item) => ({ item, tier: tierOf(item), path: pathOf(item) })) }
  })
  return { sections: sections.filter(({ rows }) => rows.length > 0), count, questionCount }
}

/**
 * The first `limit` rows of the set, book after book.
 * @param {{ book: string, rows: CalendarRow[] }[]} sections the sections `calendarRows` gives
 * @param {number} limit how many rows to keep
 * @returns {{ book: string, rows: CalendarRow[] }[]} the sections with the rows past `limit` cut away (a book with no row left is left out)
 */
export function firstRows(sections, limit) {
  let left = limit
  const kept = sections.map(({ book, rows }) => {
    const taken = rows.slice(0, Math.max(left, 0))
    left -= taken.length
    return { book, rows: taken }
  })
  return kept.filter(({ rows }) => rows.length > 0)
}
