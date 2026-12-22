// What the bar of the task seat and its "Display" menu, and the split every screen shares (splitScope.js), let the list, the kanban and the gantt show: this machine's
// books and the other machines' in the chosen order (the books the first two steps of the split let through), the tier the rows are cut to, whether done and cancelled rows
// show (`showDone` is true when done rows show, `showCancelled` when cancelled rows show, `closedMode` says how done rows stand), whether provisional rows show, whether a PJ's tasks are cut by label (`labelSplit`, read by the table, the kanban and the gantt, with `labelOrder`, how the small headings of labels stand, and `doneOrder`, how the done column of the kanban runs), and whether a row can be dragged (only in the hand's order of the tree).

import { useMemo } from 'react'
import { useDisplay } from './displayState.js'
import { orderedBooks } from './rowOrder.js'
import { HAND } from './sortData.js'
import { useSortState } from './sortState.js'
import { agentChoices, flatBooks, machineNames, resolveScope, shownBooks, splitBooks } from './splitScope.js'
import { useSplit } from './splitState.js'

const NO_MACHINES = Object.freeze([])

/**
 * @param {import('./boardData.js').Book[]} books this machine's books as the board read them
 * @param {{ machine: string, books: import('./boardData.js').Book[] }[]} [machines] the other machines' blocks
 * @param {{ machines: string[] } | null} [peers] the other machines the configuration names
 * @param {string} [today] the day the nearest-day order counts from
 * @param {{ ordered?: boolean }} [options] `ordered: false` leaves the rows as the books hold them (the table has an order of its own, in the hand's places)
 * @returns {{ books: import('./boardData.js').Book[], machines: { machine: string, books: import('./boardData.js').Book[] }[], shown: import('./boardData.js').Book[], scope: (import('./tierId.js').Tier & { only: boolean }) | null, showDone: boolean, closedMode: string, showCancelled: boolean, showProvisional: boolean, showSubtasks: boolean, openLevels: Record<string, boolean>, labelSplit: boolean, labelOrder: string, doneOrder: string, canDrag: boolean }}
 *   `books` and `machines` are what the split lets through, each in the chosen order; `shown` is both in one list (`shownBooks`), for the screens that draw all rows by one rule
 */
export function useTaskRows(books, machines = NO_MACHINES, peers = null, today = '', { ordered = true } = {}) {
  const { split } = useSplit()
  const { showDone, closedMode, showCancelled, showProvisional, showSubtasks, openLevels, labelSplit, labelOrder, doneOrder } = useDisplay()
  // the order of the tree holds among brothers whichever of the views draws them; the table has its own (table/tableSort.js)
  const { list_tree: tree } = useSortState()
  const order = ordered ? tree.order : HAND
  const names = machineNames(peers)
  const left = useMemo(() => splitBooks(books, machines, split, names.length > 0 ? names : machines.map((block) => block.machine)), [books, machines, split, names])
  const ownBooks = useMemo(() => orderedBooks(left.books, order, today), [left, order, today])
  const theirs = useMemo(() => left.machines.map((block) => ({ ...block, books: orderedBooks(block.books, order, today) })), [left, order, today])
  const shown = useMemo(() => shownBooks(ownBooks, theirs), [ownBooks, theirs])
  const agents = useMemo(() => agentChoices(books, machines), [books, machines])
  const tier = useMemo(() => resolveScope(split, flatBooks(left), agents), [split, left, agents])
  return { books: ownBooks, machines: theirs, shown, scope: tier, showDone, closedMode, showCancelled, showProvisional, showSubtasks, openLevels, labelSplit, labelOrder, doneOrder, canDrag: tree.order === HAND }
}
