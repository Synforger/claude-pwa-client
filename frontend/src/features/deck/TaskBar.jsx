// The bar at the top of the task seat, one bar for the four ways to see the rows: the switch of the view ([table | tree | kanban | gantt]), the "Display ▾" button, and the "?" that opens the help of
// the view. The button opens the face under the bar (table/ViewFace.jsx): the four filters every screen is split by, the order, the headings, the hidden columns, how done rows show, which kinds of
// row are open at first, and "save this view for this page". The view is kept in seatState.js, the split in splitState.js. A narrow bar (an iPhone) is two lines (the view; "Display ▾" and the "?").

import { useRef, useState } from 'react'
import { useIsWide } from '../../_common/useIsWide.js'
import DisplayButton from './DisplayButton.jsx'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import { GANTT, KANBAN, LIST, TABLE, useSeats } from './seatState.js'
import { useSplit } from './splitState.js'
import { seatPageKey } from './table/viewStorage.js'
import ViewFace from './table/ViewFace.jsx'
import { useDisplayMenu } from './useDisplayMenu.js'

const VIEWS = [TABLE, LIST, KANBAN, GANTT]

// From this width of the bar everything stands in one line; below it the bar is two lines.
const ONE_LINE_PX = 640

/** @param {{ t: Function }} props */
export default function TaskBar({ t }) {
  const barRef = useRef(null)
  const oneLine = useIsWide(barRef, ONE_LINE_PX)
  const [helpOpen, setHelpOpen] = useState(false)
  const menu = useDisplayMenu()
  const { taskView, choose } = useSeats()
  const { split } = useSplit()
  // the table has no help of its own yet: it reads the tree's, which names the same columns and marks
  const helpScreen = taskView === TABLE ? LIST : taskView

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
        <HelpButton t={t} open={helpOpen} onToggle={() => setHelpOpen((was) => !was)} testId="deck-task-help" />
      </div>
      {menu.open && <ViewFace t={t} faceRef={menu.faceRef} kind={taskView} pageKey={seatPageKey(split)} />}
      {helpOpen && <HelpPanel t={t} screen={helpScreen} rows={helpRows(t, helpScreen)} />}
    </div>
  )
}
