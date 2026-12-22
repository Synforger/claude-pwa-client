// One row of the gantt: its title at the left (the table's mark, level tag and title) and, in the days beside it, its bar, the flag line of its deadline and an arrow where the bar goes on past the edge of the days. A row of one end
// (a due day only, a start day only), of one day or of no day has a small tag that says what its shape stands for; a row of no day has no bar, and its tag stands at the head of the days.
// The title is always in the column at the left, whatever the width of the screen; it is never written among the days beside a bar.

import GanttBar from './GanttBar.jsx'
import GanttTitle from './GanttTitle.jsx'
import { rowLabel, tagText } from './ganttLabel.js'

/** @param {{ line: import('./ganttLines.js').GanttLine, today: string, t: Function }} props a line of a row */
export default function GanttRow({ line, today, t }) {
  const { item, level, bar, span } = line
  const label = rowLabel(line, today, t)
  const tag = tagText(line, today, t)
  const shown = line.noDate || (bar && !bar.edge)
  const tagNode = tag && shown && (
    <span
      className={`deck-gantt-tag deck-gantt-tag-${line.noDate ? 'none' : bar.tagSide}`}
      style={line.noDate ? undefined : { '--at': bar.tagSide === 'before' ? bar.from : bar.to, '--at-other': bar.tagSide === 'before' ? bar.to : bar.from }}
      data-side={line.noDate ? undefined : bar.tagSide}
      data-testid="deck-gantt-tag"
      data-tag={line.noDate ? 'none' : span.shape === 'bar' ? 'day' : span.shape}
    >
      {tag}
    </span>
  )
  return (
    <div
      className={`deck-gantt-row deck-gantt-row-${level}${line.request ? ' deck-gantt-row-request' : ''}`}
      data-testid="deck-gantt-row"
      data-row-id={item.id}
      data-line-id={`row:${line.key}`}
      data-kind={level}
      data-state={item.state}
    >
      <GanttTitle line={line} label={label} />
      <div className="deck-gantt-track">
        {bar && <GanttBar line={line} label={label} />}
        {tagNode}
        {bar && bar.deadlineAt !== null && (
          <span className="deck-gantt-deadline" style={{ '--at': bar.deadlineAt }} title={t('deck.deadline', { date: span.deadline })} data-testid="deck-gantt-deadline" data-at={bar.deadlineAt}>⚑</span>
        )}
      </div>
    </div>
  )
}
