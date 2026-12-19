// One row of the gantt: its title at the left (the lines of the levels above, the fold, the name tag and the title, as the list draws a
// row) and, in the days beside it, its bar, the flag line of its deadline and an arrow where the bar goes on past the edge of the days. A row of one end
// (a due day only, a start day only), of one day or of no day has a small tag that says what its shape stands for; a row of no day has no bar, and its tag stands at
// the head of the days.

import GanttBar from './GanttBar.jsx'
import GanttTitle from './GanttTitle.jsx'
import { rowLabel, tagText } from './ganttLabel.js'

export default function GanttRow({ row, today, toggle, picked, onPick, t }) {
  const { bar, span, kind } = row
  const label = rowLabel(row, today, t)
  const tag = tagText(row, today, t)
  const shown = row.noDate || (bar && !bar.edge)
  return (
    <div
      className={`deck-gantt-row deck-gantt-row-${kind}${row.node.isWay ? ' deck-list-way' : ''}`}
      data-testid="deck-gantt-row"
      data-row-id={row.item.id}
      data-kind={kind}
      data-state={row.item.state}
    >
      <GanttTitle row={row} label={label} toggle={toggle} picked={picked} onPick={onPick} t={t} />
      <div className="deck-gantt-track">
        {bar && <GanttBar row={row} label={label} />}
        {tag && shown && (
          <span
            className={`deck-gantt-tag deck-gantt-tag-${row.noDate ? 'none' : bar.tagSide}`}
            style={row.noDate ? undefined : { '--at': bar.tagSide === 'before' ? bar.from : bar.to }}
            data-testid="deck-gantt-tag"
            data-tag={row.noDate ? 'none' : span.shape === 'bar' ? 'day' : span.shape}
          >
            {tag}
          </span>
        )}
        {bar && bar.deadlineAt !== null && (
          <span className="deck-gantt-deadline" style={{ '--at': bar.deadlineAt }} title={t('deck.deadline', { date: span.deadline })} data-testid="deck-gantt-deadline" data-at={bar.deadlineAt}>⚑</span>
        )}
      </div>
    </div>
  )
}
