// The calendar seat: the bar over the three views (month, week, today), the 7-day outlook band, and the view the bar has picked.

import { useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from './boardState.js'
import CalendarBar from './CalendarBar.jsx'
import MonthView from './MonthView.jsx'
import OutlookBand from './OutlookBand.jsx'
import { MONTH, TODAY, useSeats } from './seatState.js'
import TodayView from './TodayView.jsx'
import WeekView from './WeekView.jsx'

const VIEWS = { [MONTH]: MonthView, [TODAY]: TodayView }

export default function CalendarSeat() {
  const t = useT()
  const { calendarView } = useSeats()
  const { loaded, books, outlook, outlookFailed } = useSyncExternalStore(subscribe, getSnapshot)
  const View = VIEWS[calendarView] || WeekView

  return (
    <div className="deck-seat deck-cal-seat" data-testid="deck-calendar-seat">
      <CalendarBar books={books} t={t} />
      <OutlookBand outlook={outlook} failed={loaded && outlookFailed} t={t} />
      <View />
    </div>
  )
}
