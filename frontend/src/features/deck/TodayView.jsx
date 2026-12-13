// The today view: one day's grid by the hour (7:00 to 22:00) with the events of the calendars and the days of the tasks of that day, and the tasks of
// the day beside it (under it on a narrow screen). It moves from day to day inside the range the week reads.

import { Suspense, lazy, useMemo, useRef } from 'react'
import { useT } from '../../i18n/t.js'
import { useIsWide } from '../../_common/useIsWide.js'
import CalendarFrame from './CalendarFrame.jsx'
import { TODAY } from './seatState.js'
import { useCalendarSeat } from './useCalendarSeat.js'
import { rangeFrom } from './weekData.js'

const WeekGrid = lazy(() => import('./WeekGrid.jsx'))

// From this width of the view the tasks stand beside the grid.
const SIDE_BY_SIDE_PX = 720

export default function TodayView() {
  const t = useT()
  const paneRef = useRef(null)
  const sideBySide = useIsWide(paneRef, SIDE_BY_SIDE_PX)
  const range = useMemo(() => rangeFrom(new Date()), [])
  const view = useCalendarSeat(TODAY, range)
  const { calendar, events, showDay } = view

  return (
    <CalendarFrame seat={TODAY} view={view} paneRef={paneRef} sideBySide={sideBySide}>
      <Suspense fallback={<span className="dim">{t('deck.loading')}</span>}>
        <WeekGrid events={events} range={range} narrow={false} oneDay onDay={showDay} onReload={calendar.status === 'no_tab' ? undefined : calendar.reload} />
      </Suspense>
    </CalendarFrame>
  )
}
