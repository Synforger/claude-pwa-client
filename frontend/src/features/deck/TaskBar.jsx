// The bar at the top of the task seat, one bar for the list, the kanban and the gantt: the switch of the view, the tiers' rows to show, the
// order, whether done and cancelled rows show, whether provisional rows show, whether the kanban shows the subtasks as cards (only in the kanban), and the "?" that opens the help of the view (the list, the kanban or the gantt). What is chosen here is kept in seatState.js and is read
// by the three views. A narrow bar (an iPhone) is two lines: the view and the check of done rows, then the tiers, the order and the "?".

import { useRef, useState } from 'react'
import { useIsWide } from '../../_common/useIsWide.js'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import { tierChoices } from './rowScope.js'
import ShowProvisional from './ShowProvisional.jsx'
import { ALL, GANTT, HAND, KANBAN, LIST, PRIORITY, YOU, useSeats } from './seatState.js'
import { tierLabel, hasSeveralAgents } from './tierId.js'

const VIEWS = [LIST, KANBAN, GANTT]
const ORDERS = [HAND, PRIORITY]

// From this width of the bar everything stands in one line; below it the bar is two lines.
const ONE_LINE_PX = 640

/** @param {{ books: import('./boardData.js').Book[], t: Function }} props `books` are the rows the tiers to pick from are found in */
export default function TaskBar({ books, t }) {
  const barRef = useRef(null)
  const oneLine = useIsWide(barRef, ONE_LINE_PX)
  const [helpOpen, setHelpOpen] = useState(false)
  const { taskView, scope, order, showClosed, showProvisional, showSubtasks, choose } = useSeats()
  const withAgent = hasSeveralAgents(books)
  const tiers = tierChoices(books)
  // A tier no row stands in any more is not among the choices, and the views let every row through for it.
  const shownScope = scope === ALL || scope === YOU || tiers.some((tier) => tier.id === scope) ? scope : ALL

  return (
    <div className={`deck-task-bar${oneLine ? '' : ' deck-task-bar-two'}`} ref={barRef} data-testid="deck-task-bar">
      <div className="deck-task-bar-line deck-task-bar-first">
        <div className="deck-task-views" role="group" aria-label={t('deck.task_view')} data-testid="deck-task-views">
          {VIEWS.map((view) => (
            <button key={view} type="button" className="deck-choice deck-task-view" aria-pressed={taskView === view} onClick={() => choose({ taskView: view })} data-testid={`deck-task-view-${view}`}>
              {t(`deck.task_view_${view}`)}
            </button>
          ))}
        </div>
        <label className="deck-task-closed">
          <input type="checkbox" checked={showClosed} onChange={(event) => choose({ showClosed: event.target.checked })} data-testid="deck-task-closed" />
          {t('deck.list_show_closed')}
        </label>
        <ShowProvisional checked={showProvisional} onChange={(checked) => choose({ showProvisional: checked })} t={t} />
        {taskView === KANBAN && (
          <label className="deck-task-closed">
            <input type="checkbox" checked={showSubtasks} onChange={(event) => choose({ showSubtasks: event.target.checked })} data-testid="deck-task-subtasks" />
            {t('deck.kanban_show_subtasks')}
          </label>
        )}
      </div>
      <div className="deck-task-bar-line deck-task-bar-second">
        <label className="deck-task-select">
          <span>{t('deck.task_scope')}</span>
          <select value={shownScope} onChange={(event) => choose({ scope: event.target.value })} data-testid="deck-task-scope">
            <option value={ALL}>{t('deck.task_scope_all')}</option>
            <option value={YOU}>{t('deck.task_scope_you')}</option>
            {tiers.map((tier) => <option key={tier.id} value={tier.id}>{t('deck.task_scope_below', { tier: tierLabel(tier, { withAgent }) })}</option>)}
          </select>
        </label>
        <label className="deck-task-select">
          <span>{t('deck.task_order')}</span>
          <select value={order} onChange={(event) => choose({ order: event.target.value })} data-testid="deck-task-order">
            {ORDERS.map((value) => <option key={value} value={value}>{t(`deck.task_order_${value}`)}</option>)}
          </select>
        </label>
        <HelpButton t={t} open={helpOpen} onToggle={() => setHelpOpen((was) => !was)} testId="deck-task-help" />
      </div>
      {helpOpen && <HelpPanel t={t} screen={taskView} rows={helpRows(t, taskView)} />}
    </div>
  )
}
