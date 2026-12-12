// One task of the gantt: its title at the left and, in the days beside it, its bar (a dot for a task of one day), the flag line of its
// deadline, and an arrow where the bar goes on past the edge of the days shown. A done task is drawn pale.

import { dayText } from './listFormat.js'

const ARROW = { before: '◀', after: '▶' }

function Bar({ row, label }) {
  const { bar, span } = row
  if (bar.edge) {
    return <span className={`deck-gantt-edge deck-gantt-edge-${bar.edge}`} title={label} data-testid="deck-gantt-edge" data-edge={bar.edge}>{ARROW[bar.edge]}</span>
  }
  const classes = ['deck-gantt-bar', `deck-gantt-bar-${row.item.state}`]
  if (span.isPoint) classes.push('deck-gantt-bar-point')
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
    >
      {bar.cutBefore && <i className="deck-gantt-arrow" aria-hidden="true">{ARROW.before}</i>}
      {bar.cutAfter && <i className="deck-gantt-arrow deck-gantt-arrow-after" aria-hidden="true">{ARROW.after}</i>}
    </span>
  )
}

export default function GanttRow({ row, today, t }) {
  const { item, span, bar } = row
  const label = `${item.title}: ${dayText(span.start, today)}${span.isPoint ? '' : ` → ${dayText(span.end, today)}`}`
  return (
    <div className="deck-gantt-row" data-testid="deck-gantt-row" data-row-id={item.id} data-state={item.state}>
      <span className="deck-gantt-title" title={label} data-testid="deck-gantt-title"><span className="deck-gantt-title-text">{item.title}</span></span>
      <div className="deck-gantt-track">
        <Bar row={row} label={label} />
        {bar.deadlineAt !== null && (
          <span className="deck-gantt-deadline" style={{ '--at': bar.deadlineAt }} title={t('deck.deadline', { date: span.deadline })} data-testid="deck-gantt-deadline" data-at={bar.deadlineAt}>⚑</span>
        )}
      </div>
    </div>
  )
}
