// The week view (Fantastical's form): the week's grid by the hour with the events of the calendars and the days of the tasks, and the tasks of the
// week beside it (the bar of the calendar seat, over it, picks the tiers). Seven days need about 640 px of grid: a narrower screen (an iPhone) gets
// three days or the week as a list, and the tasks go under the grid when there is no room beside it.

import { Suspense, lazy, useMemo, useRef } from 'react'
import { useT } from '../../i18n/t.js'
import { useIsWide } from '../../_common/useIsWide.js'
import CalendarFrame from './CalendarFrame.jsx'
import { WEEK } from './seatState.js'
import { useCalendarSeat } from './useCalendarSeat.js'
import { WIDE_GRID_PX, rangeFrom } from './weekData.js'

const WeekGrid = lazy(() => import('./WeekGrid.jsx'))

// From this width of the view the tasks stand beside the grid.
const SIDE_BY_SIDE_PX = 960

export default function WeekView() {
  const t = useT()
  const paneRef = useRef(null)
  const sevenDays = useIsWide(paneRef, WIDE_GRID_PX)
  const sideBySide = useIsWide(paneRef, SIDE_BY_SIDE_PX)
  const range = useMemo(() => rangeFrom(new Date()), [])
  const view = useCalendarSeat(WEEK, range)
  const { calendar, events, showDay } = view

  return (
    <CalendarFrame seat={WEEK} view={view} paneRef={paneRef} sideBySide={sideBySide}>
      <Suspense fallback={<span className="dim">{t('deck.loading')}</span>}>
        <WeekGrid events={events} range={range} narrow={!sevenDays} onDay={showDay} onReload={calendar.status === 'no_tab' ? undefined : calendar.reload} />
      </Suspense>
    </CalendarFrame>
  )
}
