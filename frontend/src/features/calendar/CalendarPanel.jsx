import { Suspense, lazy } from 'react'
import { useT } from '../../i18n/t.js'
import './Calendar.css'

// The calendar's frame on the ticket list: its name, ⟳, and the grid, or one line that says why there is none (no
// calendar connected to the tab's tier, or one that cannot be read). When only some of the calendars could not be read, a
// line over the grid says how many, since their busy times look free in it. FullCalendar is loaded only when there is a
// grid to draw.
const CalendarGrid = lazy(() => import('./CalendarGrid.jsx'))

function CalendarBody({ calendar, t }) {
  if (calendar.status === 'unconnected') return <p className="calendar-note" data-testid="calendar-unconnected">{t('calendar.not_connected')}</p>
  if (calendar.status === 'unreadable') return <p className="calendar-error" data-testid="calendar-error">{t('calendar.load_error')}</p>
  const loading = <span className="calendar-note">{t('common.loading')}</span>
  if (calendar.status === 'loading') return loading
  return (
    <>
      {calendar.unreadCount > 0 && <p className="calendar-error" data-testid="calendar-unread">{t('calendar.unread', { count: calendar.unreadCount })}</p>}
      <div className="calendar-body">
        <Suspense fallback={loading}>
          <CalendarGrid events={calendar.events} range={calendar.range} />
        </Suspense>
      </div>
    </>
  )
}

export default function CalendarPanel({ calendar }) {
  const t = useT()
  return (
    <section className="calendar-panel" aria-label={t('calendar.title')} data-testid="calendar-panel">
      <div className="calendar-bar">
        <span className="calendar-name">{t('calendar.title')}</span>
        <button type="button" className="calendar-reload" onClick={calendar.reload} disabled={calendar.busy} aria-label={t('calendar.reload')} title={t('calendar.reload')} data-testid="calendar-reload">⟳</button>
      </div>
      <CalendarBody calendar={calendar} t={t} />
    </section>
  )
}
