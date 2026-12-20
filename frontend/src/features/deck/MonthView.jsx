// The month view: the month's grid of days with the events of the calendars and the days of the tasks, and the tasks of the month beside it (under
// it on a narrow screen). The grid is always the month's calendar, on a phone too. The calendars are read for the days the grid shows, so that every
// month it moves to is read when it is reached.

import { Suspense, lazy, useCallback, useRef, useState } from 'react'
import { useT } from '../../i18n/t.js'
import { useIsWide } from '../../_common/useIsWide.js'
import CalendarFrame from './CalendarFrame.jsx'
import { MONTH } from './seatState.js'
import { useCalendarSeat } from './useCalendarSeat.js'
import { monthRange } from './weekData.js'
import { useZoom } from './useZoom.js'

const MonthGrid = lazy(() => import('./MonthGrid.jsx'))

// From this width of the view the tasks stand beside the grid.
const SIDE_BY_SIDE_PX = 960

export default function MonthView() {
  const t = useT()
  const paneRef = useRef(null)
  const sideBySide = useIsWide(paneRef, SIDE_BY_SIDE_PX)
  const [range, setRange] = useState(() => monthRange(new Date()))
  const view = useCalendarSeat(MONTH, range)
  const { calendar, events, showDay } = view
  const gridRef = useRef(null)
  const zoom = useZoom(MONTH, gridRef)
  // The grid says which days it shows; the same days keep the same range, so that they are not read again.
  const onRange = useCallback((next) => setRange((was) => (was.start.getTime() === next.start.getTime() && was.end.getTime() === next.end.getTime() ? was : next)), [])

  return (
    <CalendarFrame seat={MONTH} view={view} paneRef={paneRef} sideBySide={sideBySide} gridRef={gridRef} zoom={zoom} onFit={zoom.reset}>
      <Suspense fallback={<span className="dim">{t('deck.loading')}</span>}>
        <MonthGrid events={events} zoom={zoom.zoom} onRange={onRange} onDay={showDay} onReload={calendar.reload} />
      </Suspense>
    </CalendarFrame>
  )
}
