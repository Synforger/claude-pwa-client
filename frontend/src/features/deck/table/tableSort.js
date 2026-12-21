// The order of the table's rows: the columns an order is made of (up to two, each rising or falling), what a press on a heading does to them, and the comparison of two rows by them. A column the
// table does not have in this page is left out of the order. No screen, no request.

import { ASC, DESC, MAX_SORT } from './viewShape.js'

/** The states from the one that needs the eye first: moving, ready to be closed, waiting, not started, put aside, proposed, done, cancelled. */
export const STATE_ORDER = ['doing', 'done_ready', 'waiting', 'todo', 'someday', 'provisional', 'done', 'cancelled']

const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0)
const isEmpty = (value) => value === null || value === undefined || value === ''

/**
 * What a press on the heading of `column` does to the order: the first column falls to the other direction; another column becomes the first (rising) and the one that was first becomes the second.
 * @param {{ column: string, direction: string }[]} sort
 */
export function pressHeading(sort, column) {
  if (sort[0]?.column === column) return [{ column, direction: sort[0].direction === ASC ? DESC : ASC }, ...sort.slice(1)]
  const kept = sort.filter((part) => part.column !== column)
  return [{ column, direction: ASC }, ...kept].slice(0, MAX_SORT)
}

/** The order with the place `at` (0 first, 1 second) set to `part`, or taken out when `part` is null; a column stands once, in the first place that names it. */
export function setSortAt(sort, at, part) {
  const next = [...sort]
  if (part === null) next.splice(at, 1)
  else next[at] = part
  const seen = new Set()
  return next.filter((one) => one && !seen.has(one.column) && seen.add(one.column)).slice(0, MAX_SORT)
}

/** The place of `column` in the order, 1 or 2, null when it is not in it. */
export const rankOf = (sort, column) => {
  const at = sort.findIndex((part) => part.column === column)
  return at < 0 ? null : at + 1
}

/** The value of a row under a column: what the table compares (empty for a row with none, which stands last whichever way the column runs). */
function keyOf(row, column) {
  switch (column) {
    case 'name': return row.item.title
    case 'pj': return row.pj?.title ?? null
    case 'assignee': return row.holder ?? null
    case 'due': return row.item.deadline || row.item.due || null
    case 'state': {
      const at = STATE_ORDER.indexOf(row.state)
      return at < 0 ? STATE_ORDER.length : at
    }
    case 'progress': return row.progress && row.progress.total > 0 ? row.progress.done / row.progress.total : null
    case 'estimate': return row.progress ? row.progress.estimate_pct : null
    default: return null
  }
}

/** The comparison of two rows by an order. A tie is left to the hand's order and then the row's number, so that no two orders leave a tie open. */
export function comparatorOf(sort) {
  return (a, b) => {
    for (const { column, direction } of sort) {
      const left = keyOf(a, column)
      const right = keyOf(b, column)
      if (isEmpty(left) !== isEmpty(right)) return isEmpty(left) ? 1 : -1
      const by = (direction === DESC ? -1 : 1) * compare(left, right)
      if (by !== 0) return by
    }
    return a.item.position - b.item.position || a.item.id - b.item.id
  }
}

/** The rows in the order `sort` asks for (a copy), by the columns the page has. */
export function sortRows(rows, sort, columns) {
  const usable = sort.filter((part) => columns.includes(part.column))
  return [...rows].sort(comparatorOf(usable))
}
