// One row of the gantt: its title at the left (the lines of the levels above, the fold, the name tag and the title, as the list draws a
// row) and, in the days beside it, its bar, the flag line of its deadline and an arrow where the bar goes on past the edge of the days.

import GanttBar from './GanttBar.jsx'
import GanttTitle from './GanttTitle.jsx'
import { dayText } from './listFormat.js'

export default function GanttRow({ row, today, toggle, t }) {
  const { bar, span, kind } = row
  const label = span ? `${row.item.title}: ${dayText(span.start, today)}${span.isPoint ? '' : ` → ${dayText(span.end, today)}`}` : row.item.title
  return (
    <div
      className={`deck-gantt-row deck-gantt-row-${kind}${row.node.isWay ? ' deck-list-way' : ''}`}
      data-testid="deck-gantt-row"
      data-row-id={row.item.id}
      data-kind={kind}
      data-state={row.item.state}
    >
      <GanttTitle row={row} label={label} toggle={toggle} t={t} />
      <div className="deck-gantt-track">
        {bar && <GanttBar row={row} label={label} />}
        {bar && bar.deadlineAt !== null && (
          <span className="deck-gantt-deadline" style={{ '--at': bar.deadlineAt }} title={t('deck.deadline', { date: span.deadline })} data-testid="deck-gantt-deadline" data-at={bar.deadlineAt}>⚑</span>
        )}
      </div>
    </div>
  )
}
