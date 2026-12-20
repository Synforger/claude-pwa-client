// The order of what to do first (`rank`, the backend's one order) as a comparison of rows, and the books with the brothers of each parent put in the order the operator chose
// (sortData.js: the hand's places, what to do first, the nearest day, the newest, the heaviest ...). A row with no place in the one order (a goal, a project, a row done or put away)
// keeps its hand's place after the rows that have one. No screen, no request.

import { HAND, siblingOrder } from './sortData.js'

/** The order of what to do first: by `rank`, a row with none after the rows that have one. Ties keep the order they come in (`sort` is stable). */
export const byRankThenHand = (a, b) => (a.rank === null || a.rank === undefined) - (b.rank === null || b.rank === undefined) || (a.rank ?? 0) - (b.rank ?? 0)

/**
 * @param {import('./boardData.js').Book[]} books
 * @param {string} order one of the orders of the list (sortData.js `ORDERS`)
 * @param {string} today the day the nearest-day order counts from
 * @returns {import('./boardData.js').Book[]} the books themselves for the hand's order
 */
export function orderedBooks(books, order, today) {
  if (order === HAND) return books
  return books.map((book) => ({ ...book, items: siblingOrder(book.items, order, today) }))
}
