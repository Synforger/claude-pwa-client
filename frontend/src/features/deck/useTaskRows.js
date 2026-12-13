// What the bar of the task seat lets the list, the kanban and the gantt show: the books in the chosen order, the tier the rows are cut to, whether done and cancelled rows show, whether provisional rows show, and whether a row can be dragged (only in the hand's order).

import { useMemo } from 'react'
import { orderedBooks } from './rowOrder.js'
import { resolveScope } from './rowScope.js'
import { HAND, useSeats } from './seatState.js'

/**
 * @param {import('./boardData.js').Book[]} books
 * @returns {{ books: import('./boardData.js').Book[], scope: import('./tierId.js').Tier | null, showClosed: boolean, showProvisional: boolean, showSubtasks: boolean, canDrag: boolean }}
 */
export function useTaskRows(books) {
  const { scope: choice, order, showClosed, showProvisional, showSubtasks } = useSeats()
  const ordered = useMemo(() => orderedBooks(books, order), [books, order])
  const tier = useMemo(() => resolveScope(choice, books), [choice, books])
  return { books: ordered, scope: tier, showClosed, showProvisional, showSubtasks, canDrag: order === HAND }
}
