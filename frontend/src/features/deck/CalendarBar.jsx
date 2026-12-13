// The bar at the top of the calendar seat, set up as the task seat's bar is: the switch of the view (month, week, today), the tiers' rows to show
// beside the grid, and the "?" that opens the help of the screen. A narrow bar (an iPhone) is two lines: the view, then the tiers and the "?".
// What is chosen here is kept in seatState.js and is read by the three views.

import { useRef, useState } from 'react'
import { useIsWide } from '../../_common/useIsWide.js'
import CalendarHelp from './CalendarHelp.jsx'
import { tierChoices } from './rowScope.js'
import ShowProvisional from './ShowProvisional.jsx'
import { ALL, MONTH, TODAY, WEEK, YOU, useSeats } from './seatState.js'
import { hasSeveralAgents, tierLabel } from './tierId.js'

const VIEWS = [MONTH, WEEK, TODAY]

// From this width of the bar everything stands in one line; below it the bar is two lines.
const ONE_LINE_PX = 640

/** @param {{ books: import('./boardData.js').Book[], t: Function }} props `books` are the rows the tiers to pick from are found in */
export default function CalendarBar({ books, t }) {
  const barRef = useRef(null)
  const oneLine = useIsWide(barRef, ONE_LINE_PX)
  const [helpOpen, setHelpOpen] = useState(false)
  const { calendarView, calendarScope, showProvisional, choose } = useSeats()
  const withAgent = hasSeveralAgents(books)
  const tiers = tierChoices(books)
  // A tier no row stands in any more is not among the choices, and the views let every row through for it.
  const shownScope = calendarScope === ALL || calendarScope === YOU || tiers.some((tier) => tier.id === calendarScope) ? calendarScope : ALL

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
          <ShowProvisional checked={showProvisional} onChange={(checked) => choose({ showProvisional: checked })} t={t} />
        </div>
        <div className="deck-task-bar-line deck-task-bar-second">
          <label className="deck-task-select">
            <span>{t('deck.task_scope')}</span>
            <select value={shownScope} onChange={(event) => choose({ calendarScope: event.target.value })} data-testid="deck-calendar-scope">
              <option value={ALL}>{t('deck.task_scope_all')}</option>
              <option value={YOU}>{t('deck.task_scope_you')}</option>
              {tiers.map((tier) => <option key={tier.id} value={tier.id}>{t('deck.task_scope_below', { tier: tierLabel(tier, { withAgent }) })}</option>)}
            </select>
          </label>
          <button type="button" className="deck-task-help" aria-expanded={helpOpen} aria-label={t('deck.calendar_help')} title={t('deck.calendar_help')} onClick={() => setHelpOpen((was) => !was)} data-testid="deck-calendar-help">?</button>
        </div>
      </div>
      {helpOpen && <CalendarHelp t={t} onClose={() => setHelpOpen(false)} />}
    </div>
  )
}
