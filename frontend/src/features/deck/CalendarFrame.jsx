// What the views of today, the week and the month have in common: the failure of a read of the rows, the line a calendar that cannot be drawn gets,
// the grid the view gives, and the tasks of the same days beside it (over it when there is no room beside it: the day's work is read before the hours).

import { useT } from '../../i18n/t.js'
import { labelOr } from './labelOr.js'
import CalendarTasks from './CalendarTasks.jsx'
import './Board.css'
import './Week.css'

/** @param {{ seat: 'today' | 'week' | 'month', view: ReturnType<import('./useCalendarSeat.js').useCalendarSeat>, paneRef: object, sideBySide: boolean, children: import('react').ReactNode }} props
    `children` is the grid. */
export default function CalendarFrame({ seat, view, paneRef, sideBySide, children }) {
  const t = useT()
  const { readFailure, reload, calendar, note, rows, today, withAgent, scopeKey } = view
  const id = `deck-${seat}`
  const tasks = (
    <aside className="deck-week-today" aria-label={t('deck.calendar_tasks')} data-testid="deck-week-today">
      <CalendarTasks rows={rows} today={today} withAgent={withAgent} scopeKey={scopeKey} limited={!sideBySide} t={t} />
    </aside>
  )
  return (
    <div className={`deck-pane deck-pane-board deck-list deck-week deck-${seat}${sideBySide ? '' : ' deck-week-stacked'}`} ref={paneRef} data-testid={id}>
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {(note || calendar.unreadCount > 0) && (
        <div className="deck-week-notes">
          {note && (
            <span className={calendar.status === 'unreadable' ? 'deck-note deck-note-error' : 'deck-note'} data-testid={`${id}-note`} data-code={calendar.code ?? undefined}>
              {t(note, { code: calendar.code, books: calendar.unreachable.map((book) => labelOr(t, `deck.book_${book}`, book)).join(', ') })}
            </span>
          )}
          {calendar.unreadCount > 0 && <span className="deck-note deck-note-error" data-testid={`${id}-unread`}>{t('deck.week_unread', { count: calendar.unreadCount })}</span>}
        </div>
      )}
      <div className={`deck-week-body${sideBySide ? ' deck-week-body-side' : ''}`}>
        {!sideBySide && tasks}
        <div className="deck-week-calendar">{children}</div>
        {sideBySide && tasks}
      </div>
    </div>
  )
}
