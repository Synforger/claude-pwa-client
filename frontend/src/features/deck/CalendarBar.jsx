// The bar at the top of the calendar seat, set up as the task seat's bar is: the switch of the view (month, week, today), the tiers' rows to show
// beside the grid, the "Display ▾" button (its face has the check of provisional rows alone) and the "?" that opens the help of the screen. A narrow
// bar (an iPhone) is two lines: the view, then the tiers, "Display ▾" and the "?". The view and the tiers are kept in seatState.js, the check in
// displayState.js, and the three views read them.

import { useRef, useState } from 'react'
import { useIsWide } from '../../_common/useIsWide.js'
import DisplayButton from './DisplayButton.jsx'
import DisplayFace from './DisplayFace.jsx'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import { MONTH, TODAY, WEEK, useSeats } from './seatState.js'
import TierScopeSelect from './TierScopeSelect.jsx'
import { useDisplayMenu } from './useDisplayMenu.js'

const VIEWS = [MONTH, WEEK, TODAY]

// From this width of the bar everything stands in one line; below it the bar is two lines.
const ONE_LINE_PX = 640

/** @param {{ books: import('./boardData.js').Book[], t: Function }} props `books` are the rows the tiers to pick from are found in */
export default function CalendarBar({ books, t }) {
  const barRef = useRef(null)
  const oneLine = useIsWide(barRef, ONE_LINE_PX)
  const [helpOpen, setHelpOpen] = useState(false)
  const menu = useDisplayMenu()
  const { calendarView, calendarScope, choose } = useSeats()

  return (
    <div className="deck-cal-top">
      <div className={`deck-task-bar${oneLine ? '' : ' deck-task-bar-two'}`} ref={barRef} data-testid="deck-calendar-bar">
        <div className="deck-task-bar-line deck-task-bar-first">
          <div className="deck-task-views" role="group" aria-label={t('deck.calendar_view')} data-testid="deck-calendar-views">
            {VIEWS.map((view) => (
              <button key={view} type="button" className="deck-choice deck-task-view" aria-pressed={calendarView === view} onClick={() => choose({ calendarView: view })} data-testid={`deck-calendar-view-${view}`}>
                {t(`deck.calendar_view_${view}`)}
              </button>
            ))}
          </div>
        </div>
        <div className="deck-task-bar-line deck-task-bar-second">
          <TierScopeSelect books={books} value={calendarScope} onChange={(value) => choose({ calendarScope: value })} testId="deck-calendar-scope" t={t} />
          <DisplayButton t={t} open={menu.open} onToggle={menu.toggle} buttonRef={menu.buttonRef} testId="deck-calendar-display" />
          <HelpButton t={t} open={helpOpen} onToggle={() => setHelpOpen((was) => !was)} testId="deck-calendar-help" />
        </div>
        {menu.open && <DisplayFace t={t} faceRef={menu.faceRef} parts={{}} />}
      </div>
      {helpOpen && <HelpPanel t={t} screen="calendar" rows={helpRows(t, 'calendar')} />}
    </div>
  )
}
