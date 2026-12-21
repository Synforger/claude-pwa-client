// What the gantt draws: the days of the chosen width, the lines of the tables the page draws (a heading, a row with its bar, a folded line) in the order and under the headings the face chose, and the lines of
// dependence between the rows. The parts are in ganttRange.js, ganttBar.js, ganttLines.js and ganttLinks.js. No screen, no request.

import { ganttLines } from './ganttLines.js'
import { ganttLinks } from './ganttLinks.js'
import { rangeOf } from './ganttRange.js'

/**
 * @param {{ machine: string | null, books: import('./boardData.js').Book[], table: object, milestoneTable?: object | null }[]} sections the tables of the page (`table/useTablePage.js`)
 * @param {{ pressed: Map<string, boolean>, openLevels: Record<string, boolean>, showCancelled: boolean, showRequests: boolean, named: boolean, today: string, width: string }} view
 * @returns {{ range: ReturnType<typeof rangeOf>, lines: import('./ganttLines.js').GanttLine[], links: import('./ganttLinks.js').GanttLink[] }}
 */
export function ganttChart(sections, { pressed, openLevels, showCancelled, showRequests, named, today, width }) {
  const range = rangeOf(today, width)
  const lines = ganttLines(sections, { range, pressed, openLevels, showCancelled, showRequests, named })
  return { range, lines, links: ganttLinks(sections.flatMap(({ books }) => books), lines) }
}
