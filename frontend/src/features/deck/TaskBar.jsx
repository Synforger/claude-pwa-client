// The bar at the top of the task seat, one bar for the list, the kanban and the gantt: the switch of the view, the "Display ▾" button, the "?" that opens the help of the
// view (the list, the kanban or the gantt), and under them the three choices every screen is split by (SplitBar.jsx: machine, company or personal, tier). The button opens
// the face of the choices under the bar (DisplayFace.jsx: what rows show, what is open at first, and for the kanban and the gantt the order), and the list has "Order ▾", "Group ▾" and [tree | flat] beside it (SortMenu.jsx), kept on the device in displayState.js and read by the
// three views. The view is kept in seatState.js, the split in splitState.js. A narrow bar (an iPhone) is two lines (the view; "Display ▾" and the "?"), then the split.

import { useRef, useState } from 'react'
import { useIsWide } from '../../_common/useIsWide.js'
import DisplayButton from './DisplayButton.jsx'
import DisplayFace from './DisplayFace.jsx'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import { GANTT, KANBAN, LIST, useSeats } from './seatState.js'
import SplitBar from './SplitBar.jsx'
import SortMenu from './SortMenu.jsx'
import { LIST as LIST_SCREEN } from './sortData.js'
import { useDisplayMenu } from './useDisplayMenu.js'

const VIEWS = [LIST, KANBAN, GANTT]

// From this width of the bar everything stands in one line; below it the bar is two lines.
const ONE_LINE_PX = 640

/** @param {{ t: Function }} props */
export default function TaskBar({ t }) {
  const barRef = useRef(null)
  const oneLine = useIsWide(barRef, ONE_LINE_PX)
  const [helpOpen, setHelpOpen] = useState(false)
  const menu = useDisplayMenu()
  const { taskView, choose } = useSeats()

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
        <DisplayButton t={t} open={menu.open} onToggle={menu.toggle} buttonRef={menu.buttonRef} testId="deck-task-display" />
        {taskView === LIST && <SortMenu screen={LIST_SCREEN} narrow={!oneLine} t={t} testId="deck-task-sort" />}
        <HelpButton t={t} open={helpOpen} onToggle={() => setHelpOpen((was) => !was)} testId="deck-task-help" />
      </div>
      <SplitBar t={t} testId="deck-task-split" />
      {menu.open && <DisplayFace t={t} faceRef={menu.faceRef} parts={{ closed: true, subtasks: taskView === KANBAN, open: true, order: taskView !== LIST }} />}
      {helpOpen && <HelpPanel t={t} screen={taskView} rows={helpRows(t, taskView)} />}
    </div>
  )
}
