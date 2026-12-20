// One row of the gantt: its title at the left (the lines of the levels above, the fold, the name tag and the title, as the list draws a
// row) and, in the days beside it, its bar, the flag line of its deadline and an arrow where the bar goes on past the edge of the days. A row of one end
// (a due day only, a start day only), of one day or of no day has a small tag that says what its shape stands for; a row of no day has no bar, and its tag stands at
// the head of the days.
// With `inline` (a narrow view with no title column) the title moves into the days: beside the bar (to its right, or to its left in the right half of the
// days; a bar that runs most of the way across carries it on itself, ganttInline.js), with the tag of the row after it, and moves with the bar as the days
// scroll; a row with no bar has it at today's line. The title and its tag are one label that stands in a holder as wide as the days of the row, after a space
// (`lead`, or `fill` and `tail` for a label before its bar) that puts it by its bar: that way the label can be held at the edge of what is seen (Gantt.css).

import GanttBar from './GanttBar.jsx'
import GanttTitle from './GanttTitle.jsx'
import { inlinePlace } from './ganttInline.js'
import { rowLabel, tagText } from './ganttLabel.js'

export default function GanttRow({ row, range, inline, zoom = 1, viewPx = 0, today, toggle, picked, onPick, t }) {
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
  const place = inline ? inlinePlace(row, range, shown ? tag : '', viewPx, zoom) : null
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
            {place.side === 'before' && <i className="deck-gantt-inline-fill" aria-hidden="true" />}
            {place.side !== 'before' && <i className="deck-gantt-inline-lead" aria-hidden="true" />}
            <span className="deck-gantt-inline-label">
              {place.side === 'before' && tagNode}
              <GanttTitle row={row} label={label} toggle={toggle} picked={picked} onPick={onPick} inline t={t} />
              {place.side !== 'before' && tagNode}
            </span>
            {place.side === 'before' && <i className="deck-gantt-inline-tail" aria-hidden="true" />}
          </span>
        ) : tagNode}
        {bar && bar.deadlineAt !== null && (
          <span className="deck-gantt-deadline" style={{ '--at': bar.deadlineAt }} title={t('deck.deadline', { date: span.deadline })} data-testid="deck-gantt-deadline" data-at={bar.deadlineAt}>⚑</span>
        )}
      </div>
    </div>
  )
}
