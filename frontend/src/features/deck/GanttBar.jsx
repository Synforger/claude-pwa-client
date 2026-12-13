// The bar of a row of the gantt: always filled, in the colour of its level, from its start to its due day (the state is told by the mark at
// the head of its title); a row of one day is a dot; a goal's or a project's bar is a thin one with caps, sum of the rows under it. A row
// open and past its day has a red ring, and a cancelled one (shown when asked for) is pale. A bar that goes past the edge of the days ends in an arrow, and one wholly outside is an arrow.

const ARROW = { before: '◀', after: '▶' }

export default function GanttBar({ row, label }) {
  const { bar, span, kind } = row
  if (bar.edge) {
    return <span className={`deck-gantt-edge deck-gantt-edge-${bar.edge} deck-gantt-level-${kind}`} title={label} data-testid="deck-gantt-edge" data-edge={bar.edge}>{ARROW[bar.edge]}</span>
  }
  const classes = ['deck-gantt-bar', `deck-gantt-level-${kind}`]
  if (row.isSummary) classes.push('deck-gantt-bar-sum')
  else if (row.item.state === 'cancelled') classes.push('deck-gantt-bar-cancelled')
  if (span.isPoint && !row.isSummary) classes.push('deck-gantt-bar-point')
  if (row.isLate) classes.push('deck-gantt-bar-late')
  if (bar.cutBefore) classes.push('deck-gantt-bar-cut-before')
  if (bar.cutAfter) classes.push('deck-gantt-bar-cut-after')
  return (
    <span
      className={classes.join(' ')}
      style={{ '--from': bar.from, '--span': bar.to - bar.from + 1 }}
      title={label}
      data-testid="deck-gantt-bar"
      data-from={bar.from}
      data-to={bar.to}
      data-summary={row.isSummary ? 'true' : undefined}
    />
  )
}
