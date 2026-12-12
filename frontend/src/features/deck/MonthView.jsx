// The month view: the month's grid of days with either the events of the calendars or the days of the tasks (the operator's switch, the days of
// the tasks at first). A narrow screen (an iPhone) gets the month as a list. The calendars are read for the days the grid shows, so that every
// month it moves to is read when it is reached.

import { Suspense, lazy, useCallback, useRef, useState } from 'react'
import { useT } from '../../i18n/t.js'
import { useIsWide } from '../../_common/useIsWide.js'
import CalendarBar from './CalendarBar.jsx'
import OutlookBand from './OutlookBand.jsx'
import { tierLabel } from './tierId.js'
import { useCalendarSeat } from './useCalendarSeat.js'
import { WIDE_GRID_PX, monthRange } from './weekData.js'
import './Board.css'
import './Week.css'

const MonthGrid = lazy(() => import('./MonthGrid.jsx'))

export default function MonthView() {
  const t = useT()
  const paneRef = useRef(null)
  const wide = useIsWide(paneRef, WIDE_GRID_PX)
  const [range, setRange] = useState(() => monthRange(new Date()))
  // The grid says which days it shows; the same days keep the same range, so that they are not read again.
  const onRange = useCallback((next) => setRange((was) => (was.start.getTime() === next.start.getTime() && was.end.getTime() === next.end.getTime() ? was : next)), [])
  const view = useCalendarSeat('month', range)
  const { loaded, outlook, outlookFailed, readFailure, reload, open, withAgent, calendar, events } = view

  return (
    <div className="deck-pane deck-pane-board deck-week deck-month" ref={paneRef} data-testid="deck-month">
      <OutlookBand outlook={outlook} failed={loaded && outlookFailed} t={t} />
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      <CalendarBar seat="month" view={view} tierName={open ? tierLabel(open, { withAgent }) : null} t={t} />
      <div className="deck-week-body">
        <div className="deck-week-calendar">
          <Suspense fallback={<span className="dim">{t('deck.loading')}</span>}>
            <MonthGrid events={events} narrow={!wide} onRange={onRange} onReload={calendar.status === 'no_tab' ? undefined : calendar.reload} />
          </Suspense>
        </div>
      </div>
    </div>
  )
}
