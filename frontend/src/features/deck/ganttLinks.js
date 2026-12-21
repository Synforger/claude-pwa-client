// The lines of dependence of the gantt: each `depends` link of a book whose two rows stand on the screen with a bar, as the line from the end
// of the row that has to come first down (or up) to the start of the row that waits for it. A line is `broken` when the row that waits
// starts before the first is done (by days the rows have of their own, not the day they were made), or when the first ends past the
// waiting row's deadline: the lines the gantt is for. No screen, no request.

/**
 * @typedef {object} GanttLink
 * @property {string} key
 * @property {number} fromAt the place of the row that comes first among the rows from the top
 * @property {number} toAt the place of the row that waits
 * @property {number} fromGroup the box of the row that comes first (the gap between boxes is part of the line's height)
 * @property {number} toGroup the box of the row that waits
 * @property {number} fromDay the place among the days of the last day of the first row's bar
 * @property {number} toDay the place among the days of the first day of the waiting row's bar
 * @property {boolean} broken
 */

/**
 * @param {import('./boardData.js').Book[]} books
 * @param {import('./ganttRows.js').GanttRow[]} rows
 * @returns {GanttLink[]} a link whose row is folded away, left out by the view, outside the days shown or without a bar has no line
 */
export function ganttLinks(books, rows) {
  const placed = new Map(rows.filter((row) => row.kind !== 'subs' && row.bar && !row.bar.edge).map((row) => [row.key, { row, at: rows.indexOf(row) }]))
  const lines = []
  for (const book of books) {
    for (const link of book.links) {
      if (link.kind !== 'depends' || link.other_id == null) continue
      const first = placed.get(`${book.name}:${link.other_id}`)
      const waits = placed.get(`${book.name}:${link.item_id}`)
      if (!first || !waits) continue
      const startsEarly = first.row.span.hasEndDay && waits.row.span.hasStartDay && first.row.span.end > waits.row.span.start
      const pastDeadline = !!waits.row.span.deadline && first.row.span.end > waits.row.span.deadline
      lines.push({
        key: `${book.name}:${link.id}`, fromAt: first.at, toAt: waits.at, fromGroup: first.row.group, toGroup: waits.row.group, fromDay: first.row.bar.to, toDay: waits.row.bar.from, broken: startsEarly || pastDeadline,
      })
    }
  }
  return lines
}
