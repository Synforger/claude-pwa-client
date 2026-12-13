// What the gantt draws: the days of the chosen width, the rows of the tree (the list's, with its folds) with a bar each, and the lines of
// dependence between them. The parts are in ganttRange.js, ganttBar.js, ganttRows.js and ganttLinks.js. No screen, no request.

import { ganttLinks } from './ganttLinks.js'
import { ganttRows } from './ganttRows.js'
import { rangeOf } from './ganttRange.js'

/**
 * @param {import('./boardData.js').Book[]} books
 * @param {{ scope: import('./tierId.js').Tier | null, onlyYou: boolean, showClosed: boolean, showProvisional?: boolean, pressed: Map<string, boolean>, today: string, width: string }} view
 * @returns {{ range: ReturnType<typeof rangeOf>, rows: import('./ganttRows.js').GanttRow[], links: import('./ganttLinks.js').GanttLink[] }}
 */
export function ganttChart(books, { scope, onlyYou, showClosed, showProvisional = false, pressed, today, width }) {
  const range = rangeOf(today, width)
  const rows = ganttRows(books, { scope, onlyYou, showClosed, showProvisional, pressed }, range)
  return { range, rows, links: ganttLinks(books, rows) }
}
