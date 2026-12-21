// The order of the table's rows: the columns an order is made of (any number, strongest first, each rising or falling), what a press on a heading does to them, the steps of the face that add, take out, turn and
// move a column of the order, and the comparison of two rows by them. A column the table does not have in this page is left out of the order. No screen, no request.

import { ASC, DESC, HAND, SORT_COLUMNS } from './viewShape.js'

/** The states from the one that needs the eye first: moving, ready to be closed, waiting, not started, put aside, proposed, done, cancelled. */
export const STATE_ORDER = ['doing', 'done_ready', 'waiting', 'todo', 'someday', 'provisional', 'done', 'cancelled']

const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0)
const isEmpty = (value) => value === null || value === undefined || value === ''

/**
 * What a press on the heading of `column` does to the order: the first column falls to the other direction; another column becomes the first (rising) and the ones after it stay in their order.
 * @param {{ column: string, direction: string }[]} sort
 */
export function pressHeading(sort, column) {
  if (sort[0]?.column === column) return [{ column, direction: sort[0].direction === ASC ? DESC : ASC }, ...sort.slice(1)]
  return [{ column, direction: ASC }, ...sort.filter((part) => part.column !== column)]
}

/** The columns an order can still take on: the ones that are not in it. */
export const sortChoices = (sort) => SORT_COLUMNS.filter((column) => !sort.some((part) => part.column === column))

/** The order with `column` put last (rising); the order as it was when the column is in it. */
export const addSort = (sort, column) => (sort.some((part) => part.column === column) ? sort : [...sort, { column, direction: ASC }])

/** The order without the place `at`. */
export const removeSort = (sort, at) => sort.filter((_, place) => place !== at)

/** The order with the place `at` turned round. */
export const turnSort = (sort, at) => sort.map((part, place) => (place === at ? { ...part, direction: part.direction === ASC ? DESC : ASC } : part))

/** The order with the place `from` taken out and put at `to` (a drag, or a step up or down). */
export function moveSort(sort, from, to) {
  if (from === to || from < 0 || from >= sort.length || to < 0 || to >= sort.length) return sort
  const rest = sort.filter((_, place) => place !== from)
  return [...rest.slice(0, to), sort[from], ...rest.slice(to)]
}

/** The place of `column` in the order, 1 first, null when it is not in it. */
export const rankOf = (sort, column) => {
  const at = sort.findIndex((part) => part.column === column)
  return at < 0 ? null : at + 1
}

/** The value of a row under a column: what the table compares (empty for a row with none, which stands last whichever way the column runs). */
function keyOf(row, column) {
  switch (column) {
    case HAND: return row.handKey
    case 'name': return row.item.title
    case 'theme':
    case 'milestone':
    case 'project': return row.places[column][0]?.title ?? null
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

/** The comparison of two rows by an order. A tie is left to the hand's order (the places of the rows above, then its own) and then the row's number, so that no two orders leave a tie open. */
export function comparatorOf(sort) {
  return (a, b) => {
    for (const { column, direction } of sort) {
      const left = keyOf(a, column)
      const right = keyOf(b, column)
      if (isEmpty(left) !== isEmpty(right)) return isEmpty(left) ? 1 : -1
      const by = (direction === DESC ? -1 : 1) * compare(left, right)
      if (by !== 0) return by
    }
    return compare(a.handKey, b.handKey) || a.item.id - b.item.id
  }
}

/** The rows in the order `sort` asks for (a copy), by the columns the page has (`columns` are the ones it draws; the hand's order and the title are always there). */
export function sortRows(rows, sort, columns) {
  const usable = sort.filter((part) => part.column === HAND || part.column === 'name' || columns.includes(part.column))
  return [...rows].sort(comparatorOf(usable))
}
