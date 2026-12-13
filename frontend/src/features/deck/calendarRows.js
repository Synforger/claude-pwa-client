// The tasks the calendar seat shows beside its grid, the same set for today, the week and the month: the rows that have a due day or a
// deadline inside the days shown, and the rows being done (and, on today, the rows that are late). A standing row (one with a `permanent_key`), a cancelled row
// and a question of the operator (it is "your turn"'s, not a task of the days; only how many there are is counted) are left out. The
// rows come as the tree the list draws, each kept row with the rows above it. No screen, no request.

import { childrenByParent, isClosed, isHiddenProvisional } from './boardData.js'
import { isYours, rowMatcher } from './rowScope.js'
import { MONTH, TODAY } from './seatState.js'
import { addDays } from './todayData.js'
import { tierResolver } from './tierId.js'

const WORK_LEVELS = new Set(['task', 'subtask'])
const MONDAY = 1
const WEEK_DAYS = 7

// With no room beside the grid the tasks stand over it, and only this many of them are written at first.
export const FIRST_ROWS = 5

/** @typedef {{ item: import('./boardData.js').Item, tier: import('./tierId.js').Tier | null, isMember: boolean, children: CalendarNode[] }} CalendarNode
 *  `isMember` says the row is itself in the set (not only a row above one that is) */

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
 * @param {number} [days] how many days the grid of the week shows: fewer than seven (three days on a narrow screen) are those days, from `day`
 * @returns {{ from: string, to: string }} the first and the last day, both included: the day, its Monday-to-Sunday week, or its month
 */
export function shownRange(seat, day, days = WEEK_DAYS) {
  if (seat === TODAY) return { from: day, to: day }
  if (seat === MONTH) {
    const [year, month] = day.split('-').map(Number)
    const last = new Date(Date.UTC(year, month, 0)).getUTCDate()
    return { from: `${day.slice(0, 8)}01`, to: `${day.slice(0, 8)}${String(last).padStart(2, '0')}` }
  }
  if (days < WEEK_DAYS) return { from: day, to: addDays(day, days - 1) }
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
  || (item.state === 'doing' && WORK_LEVELS.has(item.level))
  || (!!lateOn && isLateOn(item, lateOn))

/**
 * Whether a row is one of the tasks of the days `range`: it has a day inside them, or it is a task or a subtask being done, or (with `lateOn`, the
 * day today is) it is late on that day.
 */
export const isListed = (item, range, lateOn = null) => isOnCalendar(item) && reachesDays(item, range, lateOn)

/**
 * The kept rows of every book as trees, goals down to subtasks, in the order the books and their rows come in.
 * @param {import('./boardData.js').Book[]} books
 * @param {{ range: { from: string, to: string }, tier: import('./tierId.js').Tier | null, onlyYou: boolean, lateOn?: string | null, showProvisional?: boolean }} view `tier` and
 *   `onlyYou` cut the rows as the bar's choice of the tiers does; `lateOn` is the day the late rows are listed on (null for none); provisional rows
 *   are left out unless `showProvisional`
 * @returns {{ sections: { book: string, nodes: CalendarNode[] }[], count: number, questionCount: number }} `count` is the rows that are themselves in
 *   the set, not the rows above them that only hold them; `questionCount` is the open questions of the operator that the days reach and are left out
 */
export function calendarRows(books, { range, tier, onlyYou, lateOn = null, showProvisional = false }) {
  let count = 0
  let questionCount = 0
  const sections = books.map((book) => {
    const tierOf = tierResolver(book.items)
    const cut = rowMatcher({ tier, onlyYou }, tierOf)
    const byId = new Map(book.items.map((item) => [item.id, item]))
    const kept = new Set()
    const members = new Set()
    for (const item of book.items) {
      if (isHiddenProvisional(item, showProvisional) || (cut && !cut(item))) continue
      if (isWorkRow(item) && isQuestion(item) && !isClosed(item) && reachesDays(item, range, lateOn)) questionCount += 1
      if (!isListed(item, range, lateOn)) continue
      count += 1
      members.add(item.id)
      for (let row = item; row && !kept.has(row.id); row = byId.get(row.parent_id)) kept.add(row.id)
    }
    const groups = childrenByParent(book.items)
    const grow = (parentId) => (groups.get(parentId) || []).filter((item) => kept.has(item.id)).map((item) => ({ item, tier: tierOf(item), isMember: members.has(item.id), children: grow(item.id) }))
    return { book: book.name, nodes: grow(null) }
  })
  return { sections: sections.filter(({ nodes }) => nodes.length > 0), count, questionCount }
}

/**
 * The first `limit` rows of the set, each with the rows above it, in the order they stand in.
 * @param {{ book: string, nodes: CalendarNode[] }[]} sections the sections `calendarRows` gives
 * @param {number} limit how many rows of the set to keep
 * @returns {{ book: string, nodes: CalendarNode[] }[]} the sections with the rows past `limit` (and the rows above only those) cut away
 */
export function firstRows(sections, limit) {
  let seen = 0
  const cut = (node) => {
    if (node.isMember) {
      if (seen >= limit) return null
      seen += 1
    }
    const children = node.children.map(cut).filter(Boolean)
    return node.isMember || children.length > 0 ? { ...node, children } : null
  }
  return sections.map(({ book, nodes }) => ({ book, nodes: nodes.map(cut).filter(Boolean) })).filter(({ nodes }) => nodes.length > 0)
}
