// The week view (Fantastical's form): the week's grid by the hour with either the events of the calendars or the days of the tasks (the
// operator's switch), the rows to do today beside it (the rows are those of the open tab's tier and below it, or all of them as the operator
// picks; the calendars' events are not cut), and the 7-day outlook over it all. Seven days need about 640 px of grid: a narrower screen (an
// iPhone) gets three days or the week as a list, and the rows to do today go under the grid when there is no room beside it.

import { Suspense, lazy, useMemo, useRef } from 'react'
import { useT } from '../../i18n/t.js'
import { useIsWide } from '../../_common/useIsWide.js'
import CalendarBar from './CalendarBar.jsx'
import OutlookBand from './OutlookBand.jsx'
import TodayList from './TodayList.jsx'
import { pickToday } from './todayData.js'
import { isInScope, tierLabel } from './tierId.js'
import { useCalendarSeat } from './useCalendarSeat.js'
import { WIDE_GRID_PX, rangeFrom } from './weekData.js'
import './Board.css'
import './Week.css'

const WeekGrid = lazy(() => import('./WeekGrid.jsx'))

// From this width of the view the rows to do today stand beside the grid.
const SIDE_BY_SIDE_PX = 960

export default function WeekView() {
  const t = useT()
  const paneRef = useRef(null)
  const sevenDays = useIsWide(paneRef, WIDE_GRID_PX)
  const sideBySide = useIsWide(paneRef, SIDE_BY_SIDE_PX)
  const range = useMemo(() => rangeFrom(new Date()), [])
  const view = useCalendarSeat('week', range)
  const { loaded, books, today, outlook, outlookFailed, readFailure, reload, open, scope, withAgent, calendar, events } = view
  const entries = useMemo(
    () => (today ? pickToday(books, today).filter(({ tier }) => !scope || isInScope(tier, scope)) : []),
    [books, today, scope],
  )

  return (
    <div className="deck-pane deck-pane-board deck-week" ref={paneRef} data-testid="deck-week">
      <OutlookBand outlook={outlook} failed={loaded && outlookFailed} t={t} />
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      <CalendarBar seat="week" view={view} tierName={open ? tierLabel(open, { withAgent }) : null} t={t} />
      <div className={`deck-week-body${sideBySide ? ' deck-week-body-side' : ''}`}>
        <div className="deck-week-calendar">
          <Suspense fallback={<span className="dim">{t('deck.loading')}</span>}>
            <WeekGrid events={events} range={range} narrow={!sevenDays} onReload={calendar.status === 'no_tab' ? undefined : calendar.reload} />
          </Suspense>
        </div>
        <aside className="deck-week-today" aria-label={t('deck.week_today')} data-testid="deck-week-today">
          <div className="deck-group-title">{t('deck.today_title', { count: entries.length })}</div>
          <TodayList entries={entries} open={open} withAgent={withAgent} t={t} />
        </aside>
      </div>
    </div>
  )
}
