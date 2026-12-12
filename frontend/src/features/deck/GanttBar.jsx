// The bar of a row of the gantt. The colour is the level's alone; the state is the bar's form: open (todo), filled (doing), hatched
// (waiting), pale (done), dashed (provisional); a row of one day is a dot; a goal's or a project's bar is a thin one with caps, sum of the
// rows under it. A row open and past its day is red. A bar that goes past the edge of the days ends in an arrow, and one wholly outside is an arrow.

const ARROW = { before: '◀', after: '▶' }

export default function GanttBar({ row, label }) {
  const { bar, span, kind } = row
  if (bar.edge) {
    return <span className={`deck-gantt-edge deck-gantt-edge-${bar.edge} deck-gantt-level-${kind}`} title={label} data-testid="deck-gantt-edge" data-edge={bar.edge}>{ARROW[bar.edge]}</span>
  }
  const classes = ['deck-gantt-bar', `deck-gantt-level-${kind}`]
  if (row.isSummary) classes.push('deck-gantt-bar-sum')
  else classes.push(`deck-gantt-bar-${row.item.state}`)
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
