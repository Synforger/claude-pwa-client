// The bar at the top of the task seat, one bar for the list, the kanban and the gantt: the switch of the view, the tiers' rows to show, the "Display ▾"
// button and the "?" that opens the help of the view (the list, the kanban or the gantt). The button opens the face of the choices under the bar
// (DisplayFace.jsx: what rows show, what is open at first, the order), kept on the device in displayState.js and read by the three views. What the
// bar itself chooses (the view, the tiers) is kept in seatState.js. A narrow bar (an iPhone) is two lines: the view, then the tiers, "Display ▾" and the "?".

import { useRef, useState } from 'react'
import { useIsWide } from '../../_common/useIsWide.js'
import DisplayButton from './DisplayButton.jsx'
import DisplayFace from './DisplayFace.jsx'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import { GANTT, KANBAN, LIST, useSeats } from './seatState.js'
import TierScopeSelect from './TierScopeSelect.jsx'
import { useDisplayMenu } from './useDisplayMenu.js'

const VIEWS = [LIST, KANBAN, GANTT]

// From this width of the bar everything stands in one line; below it the bar is two lines.
const ONE_LINE_PX = 640

/** @param {{ books: import('./boardData.js').Book[], t: Function }} props `books` are the rows the tiers to pick from are found in */
export default function TaskBar({ books, t }) {
  const barRef = useRef(null)
  const oneLine = useIsWide(barRef, ONE_LINE_PX)
  const [helpOpen, setHelpOpen] = useState(false)
  const menu = useDisplayMenu()
  const { taskView, scope, choose } = useSeats()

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
      </div>
      <div className="deck-task-bar-line deck-task-bar-second">
        <TierScopeSelect books={books} value={scope} onChange={(value) => choose({ scope: value })} testId="deck-task-scope" t={t} />
        <DisplayButton t={t} open={menu.open} onToggle={menu.toggle} buttonRef={menu.buttonRef} testId="deck-task-display" />
        <HelpButton t={t} open={helpOpen} onToggle={() => setHelpOpen((was) => !was)} testId="deck-task-help" />
      </div>
      {menu.open && <DisplayFace t={t} faceRef={menu.faceRef} parts={{ closed: true, subtasks: taskView === KANBAN, open: true, order: true }} />}
      {helpOpen && <HelpPanel t={t} screen={taskView} rows={helpRows(t, taskView)} />}
    </div>
  )
}
