// The week view (Fantastical's form): the week's grid by the hour with the events of the calendars and the days of the tasks, and the tasks of the
// week beside it (the bar of the calendar seat, over it, picks the tiers). The grid is always seven days, on a phone too; the tasks go under the grid
// when there is no room beside it.

import { Suspense, lazy, useCallback, useMemo, useRef } from 'react'
import { useT } from '../../i18n/t.js'
import { useIsWide } from '../../_common/useIsWide.js'
import CalendarFrame from './CalendarFrame.jsx'
import { WEEK } from './seatState.js'
import { useCalendarSeat } from './useCalendarSeat.js'
import { rangeFrom } from './weekData.js'
import { weekEffective } from './weekZoom.js'
import { useWeekFit } from './useWeekFit.js'
import { useZoom } from './useZoom.js'

const WeekGrid = lazy(() => import('./WeekGrid.jsx'))

// From this width of the view the tasks stand beside the grid.
const SIDE_BY_SIDE_PX = 960

export default function WeekView() {
  const t = useT()
  const paneRef = useRef(null)
  const sideBySide = useIsWide(paneRef, SIDE_BY_SIDE_PX)
  const range = useMemo(() => rangeFrom(new Date()), [])
  const view = useCalendarSeat(WEEK, range)
  const { calendar, events, showDay } = view
  const gridRef = useRef(null)
  const effective = useCallback((value) => weekEffective(gridRef.current, value), [])
  const zoom = useZoom(WEEK, gridRef, { effective })
  const weekFit = useWeekFit(gridRef, zoom.fitTo, { oneDay: false, stacked: !sideBySide })

  return (
    <CalendarFrame seat={WEEK} view={view} paneRef={paneRef} sideBySide={sideBySide} gridRef={gridRef} zoom={zoom} onFit={weekFit.fit}>
      <Suspense fallback={<span className="dim">{t('deck.loading')}</span>}>
        <WeekGrid events={events} range={range} zoom={zoom.zoom} onDay={showDay} onReload={calendar.reload} onFitted={zoom.redraw} onSettled={weekFit.onSettled} />
      </Suspense>
    </CalendarFrame>
  )
}
