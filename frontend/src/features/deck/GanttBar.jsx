// The shape of a line of the gantt, in the colour of its level (the state is told by the mark at the head of its title):
//   - a bar from its start to its due day, always filled; a row of one day is a dot; a theme's or a PJ's bar (and a heading's) is a thin one with caps, sum of the rows under it;
//   - a dot on its due day (the one a row of one day is), for a row with a due day and no start;
//   - a bar that fades away to the right, for a row with a start and no due day (its end is not decided): from its start up to today.
// A row whose due day follows nothing (an estimate) is drawn dashed and pale. A row open and past its day has a red ring, and a cancelled one (shown when asked for) is pale. A bar that goes past the edge of the days has an arrow
// beside its cut end (◀ before the first day, ▶ after the last), and one wholly outside is an arrow alone.

import { isEstimateDue } from './dueKind.js'

const ARROW = { before: '◀', after: '▶' }
const HEADING_LEVEL = 'heading'

/** The arrow beside the end of a bar that goes on past the edge of the days. */
function CutArrow({ side, level, label }) {
  return <span className={`deck-gantt-cut deck-gantt-cut-${side} deck-gantt-level-${level}`} title={label} data-testid="deck-gantt-cut" data-cut={side}>{ARROW[side]}</span>
}

/** @param {{ line: import('./ganttLines.js').GanttLine, label?: string }} props a row or a heading that has a bar */
export default function GanttBar({ line, label }) {
  const { bar, span, item } = line
  const level = line.level ?? HEADING_LEVEL
  const isSummary = line.isSummary || line.type === 'heading'
  if (bar.edge) {
    return <span className={`deck-gantt-edge deck-gantt-edge-${bar.edge} deck-gantt-level-${level}`} title={label} data-testid="deck-gantt-edge" data-edge={bar.edge}>{ARROW[bar.edge]}</span>
  }
  const classes = ['deck-gantt-bar', `deck-gantt-level-${level}`]
  if (isSummary) classes.push('deck-gantt-bar-sum')
  else if (item.state === 'cancelled') classes.push('deck-gantt-bar-cancelled')
  if (span.shape === 'due') classes.push('deck-gantt-bar-due')
  if (span.shape === 'open') classes.push('deck-gantt-bar-open')
  if (span.isPoint && !isSummary) classes.push('deck-gantt-bar-point')
  if (!isSummary && span.endIsDue && isEstimateDue(item)) classes.push('deck-gantt-bar-estimate')
  if (line.isLate) classes.push('deck-gantt-bar-late')
  if (bar.cutBefore) classes.push('deck-gantt-bar-cut-before')
  if (bar.cutAfter) classes.push('deck-gantt-bar-cut-after')
  return (
    <>
      {bar.cutBefore && <CutArrow side="before" level={level} label={label} />}
      <span
        className={classes.join(' ')}
        style={{ '--from': bar.from, '--span': bar.to - bar.from + 1 }}
        title={label}
        data-testid="deck-gantt-bar"
        data-shape={isSummary ? 'sum' : span.shape}
        data-from={bar.from}
        data-to={bar.to}
        data-summary={isSummary ? 'true' : undefined}
      />
      {bar.cutAfter && <CutArrow side="after" level={level} label={label} />}
    </>
  )
}
