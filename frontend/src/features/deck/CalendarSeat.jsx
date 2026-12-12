// The calendar seat: the switch between the week and the month, the 7-day outlook band, and the view picked (the screen of today comes later).

import { useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from './boardState.js'
import MonthView from './MonthView.jsx'
import OutlookBand from './OutlookBand.jsx'
import { MONTH, WEEK, useSeats } from './seatState.js'
import WeekView from './WeekView.jsx'

const VIEWS = [MONTH, WEEK]

export default function CalendarSeat() {
  const t = useT()
  const { calendarView, choose } = useSeats()
  const { loaded, outlook, outlookFailed } = useSyncExternalStore(subscribe, getSnapshot)
  const View = calendarView === MONTH ? MonthView : WeekView

  return (
    <div className="deck-seat" data-testid="deck-calendar-seat">
      <div className="deck-task-bar" data-testid="deck-calendar-bar">
        <div className="deck-task-bar-line">
          <div className="deck-task-views" role="group" aria-label={t('deck.calendar_view')} data-testid="deck-calendar-views">
            {VIEWS.map((view) => (
              <button key={view} type="button" className="deck-choice deck-task-view" aria-pressed={calendarView === view} onClick={() => choose({ calendarView: view })} data-testid={`deck-calendar-view-${view}`}>
                {t(`deck.calendar_view_${view}`)}
              </button>
            ))}
          </div>
        </div>
      </div>
      <OutlookBand outlook={outlook} failed={loaded && outlookFailed} t={t} />
      <View />
    </div>
  )
}
