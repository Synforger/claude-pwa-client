// One row of the gantt: its title at the left (the lines of the levels above, the fold, the name tag and the title, as the list draws a
// row) and, in the days beside it, its bar, the flag line of its deadline and an arrow where the bar goes on past the edge of the days. A row of one end
// (a due day only, a start day only), of one day or of no day has a small tag that says what its shape stands for; a row of no day has no bar, and its tag stands at
// the head of the days.
// With `inline` (a narrow view with no title column) the title moves into the days: beside the bar (to its right, or to its left in the right half of the
// days), with the tag of the row after it, and moves with the bar as the days scroll; a row with no bar has it at today's line.

import GanttBar from './GanttBar.jsx'
import GanttTitle from './GanttTitle.jsx'
import { rowLabel, tagText } from './ganttLabel.js'

/** Where the title of a row stands among the days when it is written beside the bar: its side and the place of the day it is set against. */
function inlinePlace(row, range) {
  const { bar } = row
  if (!bar) return { side: 'after', at: range.todayAt, edge: null }
  if (bar.edge === 'before') return { side: 'after', at: 0, edge: 'before' }
  if (bar.edge === 'after') return { side: 'before', at: range.days.length - 1, edge: 'after' }
  // A bar that fills the left of the days leaves no room there: the title goes to its right, past the days where it must, and the days scroll to it.
  if (bar.tagSide === 'before' && bar.from >= 2) return { side: 'before', at: bar.from, edge: null }
  return { side: 'after', at: bar.to, edge: null }
}

export default function GanttRow({ row, range, inline, today, toggle, picked, onPick, t }) {
  const { bar, span, kind } = row
  const label = rowLabel(row, today, t)
  const tag = tagText(row, today, t)
  const shown = row.noDate || (bar && !bar.edge)
  const tagNode = tag && shown && (
    <span
      className={`deck-gantt-tag deck-gantt-tag-${row.noDate ? 'none' : bar.tagSide}`}
      style={row.noDate ? undefined : { '--at': bar.tagSide === 'before' ? bar.from : bar.to }}
      data-testid="deck-gantt-tag"
      data-tag={row.noDate ? 'none' : span.shape === 'bar' ? 'day' : span.shape}
    >
      {tag}
    </span>
  )
  const place = inline ? inlinePlace(row, range) : null
  return (
    <div
      className={`deck-gantt-row deck-gantt-row-${kind}${row.node.isWay ? ' deck-list-way' : ''}`}
      data-testid="deck-gantt-row"
      data-row-id={row.item.id}
      data-kind={kind}
      data-state={row.item.state}
    >
      {!inline && <GanttTitle row={row} label={label} toggle={toggle} picked={picked} onPick={onPick} t={t} />}
      <div className="deck-gantt-track">
        {bar && <GanttBar row={row} label={label} />}
        {inline ? (
          <span
            className={`deck-gantt-inline deck-gantt-inline-${place.side}${place.edge ? ` deck-gantt-inline-edge-${place.edge}` : ''}`}
            style={{ '--at': place.at }}
            data-testid="deck-gantt-inline"
            data-side={place.side}
          >
            {place.side === 'before' && tagNode}
            <GanttTitle row={row} label={label} toggle={toggle} picked={picked} onPick={onPick} inline t={t} />
            {place.side === 'after' && tagNode}
          </span>
        ) : tagNode}
        {bar && bar.deadlineAt !== null && (
          <span className="deck-gantt-deadline" style={{ '--at': bar.deadlineAt }} title={t('deck.deadline', { date: span.deadline })} data-testid="deck-gantt-deadline" data-at={bar.deadlineAt}>⚑</span>
        )}
      </div>
    </div>
  )
}
