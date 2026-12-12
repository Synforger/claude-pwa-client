// The lines of dependence over the rows of the gantt: from the end of the bar of the row that comes first, along its row and then down (or
// up) at the day the waiting row starts, to an arrow at the start of its bar. The layer has the grid of the days and of the rows, so a line is
// placed by days and rows like a bar. A line that is broken (the waiting row starts before the first is done, or past its deadline) is red.

export default function GanttLinks({ links, rowCount }) {
  if (links.length === 0) return null
  return (
    <div className="deck-gantt-links" style={{ gridTemplateRows: `repeat(${rowCount}, var(--gantt-row))` }} aria-hidden="true" data-testid="deck-gantt-links">
      {links.map((link) => {
        const dayFrom = link.fromDay + 1
        const dayTo = link.toDay + 1
        const rowFrom = link.fromAt + 1
        const rowTo = link.toAt + 1
        const top = Math.min(rowFrom, rowTo)
        const bottom = Math.max(rowFrom, rowTo)
        return (
          <div key={link.key} className={`deck-gantt-link${link.broken ? ' deck-gantt-link-broken' : ''}`} style={{ display: 'contents' }} data-testid="deck-gantt-link" data-broken={link.broken ? 'true' : undefined}>
            {dayTo > dayFrom + 1 && <i className="deck-gantt-link-run" style={{ gridRow: rowFrom, gridColumn: `${dayFrom + 1} / ${dayTo}` }} />}
            <i className="deck-gantt-link-drop" style={{ gridRow: `${top} / ${bottom + 1}`, gridColumn: dayTo }} />
            <i className="deck-gantt-link-head" style={{ gridRow: rowTo, gridColumn: dayTo }}>▶</i>
          </div>
        )
      })}
    </div>
  )
}
