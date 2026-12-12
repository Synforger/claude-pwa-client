// The chart of the gantt: the axis of days (a date over each Monday; the line of today runs down from its day), and the projects, each a header over its tasks'
// rows. It reads like a table whose title column stays at the left while the days scroll.

import GanttRow from './GanttRow.jsx'
import { isMonday } from './ganttData.js'
import LevelTag from './LevelTag.jsx'
import { dayText } from './listFormat.js'

export default function GanttChart({ range, groups, today, t }) {
  return (
    <div className="deck-gantt-chart" style={{ '--gantt-days': range.days.length, '--gantt-today': range.todayAt }} data-testid="deck-gantt-chart">
      <div className="deck-gantt-axis">
        <span className="deck-gantt-title" />
        <div className="deck-gantt-track deck-gantt-days">
          {range.days.map((day) => (
            <span
              key={day}
              className={`deck-gantt-day${isMonday(day) ? ' deck-gantt-day-monday' : ''}`}
              title={day === today ? t('deck.gantt_today') : undefined}
              data-testid="deck-gantt-day"
              data-day={day}
              data-today={day === today ? 'true' : undefined}
            >
              {isMonday(day) && <span className="deck-gantt-day-label">{dayText(day, today)}</span>}
            </span>
          ))}
        </div>
      </div>
      <div className="deck-gantt-body">
        {groups.map((group) => (
          <section key={group.key} className="deck-gantt-group" data-testid="deck-gantt-group" data-book={group.book}>
            <div className="deck-gantt-group-head" data-testid="deck-gantt-project">
              <span className="deck-gantt-title">
                {group.project && <LevelTag level="project" />}
                <span className="deck-gantt-project-name" title={group.project ? group.project.title : undefined}>{group.project ? group.project.title : t('deck.gantt_no_project')}</span>
              </span>
              <div className="deck-gantt-track" />
            </div>
            {group.rows.map((row) => <GanttRow key={row.key} row={row} today={today} t={t} />)}
          </section>
        ))}
      </div>
    </div>
  )
}
