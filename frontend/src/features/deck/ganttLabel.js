// The words that tell one row of the gantt apart whatever the width of its title column: its title and the days of its bar, and the tag a row of one end
// (a due day only, a start day only), of one day or of no day carries beside its shape, and how sure the due day of a bar is. No screen, no request.

import { dueKindText } from './dueKind.js'
import { dayText } from './listFormat.js'

/**
 * The tag of a row whose shape does not say its days by itself, `''` for a bar of two days: `Due 12/21` (a dot on the due day; `Deadline 12/21` when the end is the deadline, as the rest of Deck says them),
 * `Start 12/19, no due day` (a bar that fades away), `12/19 only` (a dot, one day), `No days` (a row with no bar).
 * @param {import('./ganttLines.js').GanttLine} row
 */
export function tagText(row, today, t) {
  const { span } = row
  if (!span) return row.noDate ? t('deck.gantt_tag_none') : ''
  if (span.shape === 'due') return t(span.endIsDue ? 'deck.due' : 'deck.deadline', { date: dayText(span.end, today) })
  if (span.shape === 'open') return t('deck.gantt_tag_start', { date: dayText(span.start, today) })
  return span.isPoint && !row.isSummary ? t('deck.gantt_tag_day', { date: dayText(span.start, today) }) : ''
}

/** The days of a bar as `12/10 → 12/14` (a day of this year drops its year), `12/10` for a bar of one day, the tag for a row of one end, empty for a row with no bar. */
export function barDaysText(row, today, t) {
  const { span } = row
  if (!span) return row.noDate ? tagText(row, today, t) : ''
  if (span.shape !== 'bar') return tagText(row, today, t)
  return span.isPoint ? dayText(span.start, today) : `${dayText(span.start, today)} → ${dayText(span.end, today)}`
}

/** `title: days` for the tooltip and the screen reader, the title alone for a row with no bar and no tag; a row whose bar ends on its due day adds how sure that day is (`(Estimated due day)`). */
export function rowLabel(row, today, t) {
  const days = barDaysText(row, today, t)
  const sure = row.span?.endIsDue && !row.isSummary ? dueKindText(row.item, t) : ''
  const label = days ? `${row.item.title}: ${days}` : row.item.title
  return sure ? `${label} (${sure})` : label
}
