// The chart of the gantt: the axis of days (a date over each day the width names), the rows of the tree, and over them the lines of
// dependence. It reads like a table whose title column stays at the left while the days scroll. The rows stand in boxes, one for each goal (and one for the milestones),
// with a gap between them, so that the line of a goal's colour at the left stops where the goal's rows do.

import { Fragment } from 'react'
import GanttLinks from './GanttLinks.jsx'
import GanttRow from './GanttRow.jsx'
import { isTick } from './ganttRange.js'
import { gapPxOf, rowPxOf } from './ganttZoom.js'

/** The words over a day of the axis: the day (with the year's last two digits in front when it is not this year's) for a day or a week, the month for the first of a month. */
function tickText(day, range, today, t) {
  if (!isTick(day, range.tick)) return ''
  if (range.tick === 'month') return t('deck.gantt_month', { month: Number(day.slice(5, 7)) })
  const [year, month, date] = day.split('-')
  const monthDay = `${Number(month)}/${Number(date)}`
  return today.startsWith(year) ? monthDay : `'${year.slice(2)} ${monthDay}`
}

/** The column a day of the axis stands in; a day that carries a date takes the columns up to the next one. */
function dayColumns(at, days, tick) {
  if (!isTick(days[at], tick)) return at + 1
  const next = days.findIndex((day, index) => index > at && isTick(day, tick))
  return `${at + 1} / ${(next === -1 ? days.length : next) + 1}`
}

/** The rows cut into the boxes `ganttRows.js` gave them, in order. */
function boxesOf(rows) {
  const boxes = []
  for (const row of rows) {
    if (row.group === boxes.length) boxes.push([])
    boxes[row.group].push(row)
  }
  return boxes
}

export default function GanttChart({ chart, zoom = 1, inline, viewPx, today, toggle, t }) {
  const { range, rows, links } = chart
  return (
    <div
      className={`deck-gantt-chart${inline ? ' deck-gantt-chart-inline' : ''}`}
      style={{ '--gantt-days': range.days.length, '--gantt-today': range.todayAt, '--gantt-day': `calc(${range.dayPx}px * var(--deck-zoom, 1))`, '--gantt-row': `${rowPxOf(zoom)}px`, '--gantt-gap': `${gapPxOf(zoom)}px` }}
      data-testid="deck-gantt-chart"
      data-width={range.width}
      data-titles={inline ? 'inline' : 'column'}
    >
      <div className="deck-gantt-axis">
        {!inline && <span className="deck-gantt-title" />}
        <div className="deck-gantt-track deck-gantt-days">
          {range.days.map((day, at) => (
            <span
              key={day}
              className={`deck-gantt-day${isTick(day, range.tick) ? ' deck-gantt-day-tick' : ''}`}
              style={{ gridColumn: dayColumns(at, range.days, range.tick) }}
              title={day === today ? t('deck.gantt_today') : undefined}
              data-testid="deck-gantt-day"
              data-day={day}
              data-today={day === today ? 'true' : undefined}
            >
              <span className="deck-gantt-day-label">{tickText(day, range, today, t)}</span>
            </span>
          ))}
        </div>
      </div>
      <div className="deck-gantt-body">
        {boxesOf(rows).map((box, at) => (
          <Fragment key={box[0].key}>
            {at > 0 && (
              <div className="deck-gantt-gap" aria-hidden="true" data-testid="deck-gantt-gap">
                {!inline && <span className="deck-gantt-title" />}
                <div className="deck-gantt-track" />
              </div>
            )}
            <div className="deck-gantt-box" data-testid="deck-gantt-box" data-box-kind={box[0].kind}>
              {box.map((row) => <GanttRow key={row.key} row={row} range={range} inline={inline} zoom={zoom} viewPx={viewPx} today={today} toggle={toggle} t={t} />)}
            </div>
          </Fragment>
        ))}
        <GanttLinks links={links} rowCount={rows.length} groupCount={chart.groupCount} rowHeight={rowPxOf(zoom)} gapHeight={gapPxOf(zoom)} dayCount={range.days.length} dayPx={range.dayPx * zoom} />
      </div>
    </div>
  )
}
