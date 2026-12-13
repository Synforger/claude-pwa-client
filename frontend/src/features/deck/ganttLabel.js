// The words that tell one row of the gantt apart whatever the width of its title column: its title and the days of its bar. No screen, no request.

import { dayText } from './listFormat.js'

/** The days of a bar as `12/10` or `12/10 → 12/14` (a day of this year drops its year), empty for a row with no bar. */
export function barDaysText(span, today) {
  if (!span) return ''
  return span.isPoint ? dayText(span.start, today) : `${dayText(span.start, today)} → ${dayText(span.end, today)}`
}

/** `title: days` for the tooltip and the screen reader, the title alone for a row with no bar. */
export function rowLabel(row, today) {
  const days = barDaysText(row.span, today)
  return days ? `${row.item.title}: ${days}` : row.item.title
}
