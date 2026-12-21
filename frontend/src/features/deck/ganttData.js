// What the gantt draws: the days of the chosen width, the rows of the tree (the list's, with its folds) with a bar each, in boxes (one for each goal), and the lines of
// dependence between them. The parts are in ganttRange.js, ganttBar.js, ganttRows.js and ganttLinks.js. No screen, no request.

import { ganttLinks } from './ganttLinks.js'
import { ganttRows } from './ganttRows.js'
import { rangeOf } from './ganttRange.js'

/**
 * @param {import('./boardData.js').Book[]} books
 * @param {{ scope: import('./tierId.js').Tier | null, showDone: boolean, showCancelled: boolean, showProvisional?: boolean, pressed: Map<string, boolean>, openLevels?: Record<string, boolean>, labelSplit?: boolean, today: string, width: string }} view
 * @returns {{ range: ReturnType<typeof rangeOf>, rows: import('./ganttRows.js').GanttRow[], links: import('./ganttLinks.js').GanttLink[], groupCount: number }}
 */
export function ganttChart(books, { scope, showDone, showCancelled, showProvisional = false, labelSplit = true, pressed, openLevels, today, width }) {
  const range = rangeOf(today, width)
  const rows = ganttRows(books, { scope, showDone, showCancelled, showProvisional, labelSplit, pressed, openLevels }, range)
  return { range, rows, links: ganttLinks(books, rows), groupCount: rows.length > 0 ? rows[rows.length - 1].group + 1 : 0 }
}
