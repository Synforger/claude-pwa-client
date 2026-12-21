// The shape of a row of the gantt, in the colour of its level (the state is told by the mark at the head of its title):
//   - a bar from its start to its due day, always filled; a row of one day is a dot; a goal's or a project's bar is a thin one with caps, sum of the rows under it;
//   - a dot on its due day (the one a row of one day is), for a row with a due day and no start;
//   - a bar that fades away to the right, for a row with a start and no due day (its end is not decided): from its start up to today.
// A row whose due day follows nothing (an estimate) is drawn dashed and pale. A row open and past its day has a red ring, and a cancelled one (shown when asked for) is pale. A bar that goes past the edge of the days has an arrow
// beside its cut end (◀ before the first day, ▶ after the last), and one wholly outside is an arrow alone.

import { isEstimateDue } from './dueKind.js'

const ARROW = { before: '◀', after: '▶' }

/** The arrow beside the end of a bar that goes on past the edge of the days. */
function CutArrow({ side, kind, label }) {
  return <span className={`deck-gantt-cut deck-gantt-cut-${side} deck-gantt-level-${kind}`} title={label} data-testid="deck-gantt-cut" data-cut={side}>{ARROW[side]}</span>
}

export default function GanttBar({ row, label }) {
  const { bar, span, kind } = row
  if (bar.edge) {
    return <span className={`deck-gantt-edge deck-gantt-edge-${bar.edge} deck-gantt-level-${kind}`} title={label} data-testid="deck-gantt-edge" data-edge={bar.edge}>{ARROW[bar.edge]}</span>
  }
  const classes = ['deck-gantt-bar', `deck-gantt-level-${kind}`]
  if (row.isSummary) classes.push('deck-gantt-bar-sum')
  else if (row.item.state === 'cancelled') classes.push('deck-gantt-bar-cancelled')
  if (span.shape === 'due') classes.push('deck-gantt-bar-due')
  if (span.shape === 'open') classes.push('deck-gantt-bar-open')
  if (span.isPoint && !row.isSummary) classes.push('deck-gantt-bar-point')
  if (!row.isSummary && span.endIsDue && isEstimateDue(row.item)) classes.push('deck-gantt-bar-estimate')
  if (row.isLate) classes.push('deck-gantt-bar-late')
  if (bar.cutBefore) classes.push('deck-gantt-bar-cut-before')
  if (bar.cutAfter) classes.push('deck-gantt-bar-cut-after')
  return (
    <>
      {bar.cutBefore && <CutArrow side="before" kind={kind} label={label} />}
      <span
        className={classes.join(' ')}
        style={{ '--from': bar.from, '--span': bar.to - bar.from + 1 }}
        title={label}
        data-testid="deck-gantt-bar"
        data-shape={row.isSummary ? 'sum' : span.shape}
        data-from={bar.from}
        data-to={bar.to}
        data-summary={row.isSummary ? 'true' : undefined}
      />
      {bar.cutAfter && <CutArrow side="after" kind={kind} label={label} />}
    </>
  )
}
