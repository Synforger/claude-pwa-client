// The two orders of the task seat: the hand's order (the places the operator gave, `position`) and the order of what to do first
// (`rank`, the backend's one order). A row with no place in the one order (a goal, a project, a row done or put away) keeps its hand's
// place after the rows that have one. No screen, no request.

import { childrenByParent } from './boardData.js'
import { PRIORITY } from './displayState.js'

/** The order of what to do first: by `rank`, a row with none after the rows that have one. Ties keep the order they come in (`sort` is stable). */
export const byRankThenHand = (a, b) => (a.rank === null || a.rank === undefined) - (b.rank === null || b.rank === undefined) || (a.rank ?? 0) - (b.rank ?? 0)

/** The rows with new `position`s that put the brothers of each parent in the order of what to do first. */
function priorityItems(items) {
  const place = new Map()
  for (const group of childrenByParent(items).values()) {
    // `sort` keeps the hand's order of rows that tie, and the group comes in the hand's order.
    const sorted = [...group].sort(byRankThenHand)
    sorted.forEach((item, at) => place.set(item.id, at))
  }
  return items.map((item) => ({ ...item, position: place.get(item.id) ?? item.position }))
}

/**
 * @param {import('./boardData.js').Book[]} books
 * @param {string} order `HAND` or `PRIORITY`
 * @returns {import('./boardData.js').Book[]} the books themselves for the hand's order
 */
export function orderedBooks(books, order) {
  if (order !== PRIORITY) return books
  return books.map((book) => ({ ...book, items: priorityItems(book.items) }))
}
