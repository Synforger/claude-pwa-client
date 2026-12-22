// The bar at the top of the task seat and of the page of a theme, a milestone or a PJ, one bar for the three ways to see the rows: the switch of the view ([table | kanban | gantt]), the "Display ▾" button, and the "?" that opens the
// help of the view; under them the band that says the headings, the order and the default preset in force (table/ViewBand.jsx). The button opens the face under the bar (table/ViewFace.jsx): the four filters every screen is split
// by, the kind of row, the headings, the order, the columns, how done rows show, which kinds of row are open at first, and the presets. The view is kept in seatState.js, the split in splitState.js. A narrow bar (an iPhone) is
// two lines (the view; "Display ▾" and the "?").

import { useRef, useState } from 'react'
import { useIsWide } from '../../_common/useIsWide.js'
import DisplayButton from './DisplayButton.jsx'
import HelpButton from './HelpButton.jsx'
import HelpPanel from './HelpPanel.jsx'
import { helpRows } from './helpRows.js'
import { GANTT, KANBAN, TABLE, useSeats } from './seatState.js'
import { SCREEN_TASKS } from './table/presetState.js'
import { COLUMNS_FROM_PX } from './table/tableWidth.js'
import ViewBand from './table/ViewBand.jsx'
import ViewFace from './table/ViewFace.jsx'
import { useDisplayMenu } from './useDisplayMenu.js'

const VIEWS = [TABLE, KANBAN, GANTT]

// From the width `COLUMNS_FROM_PX` of the bar everything stands in one line; below it the bar is two lines.

/** @param {{ t: Function, screen?: string }} props `screen` is the screen the presets are for (the task seat's unless the bar is the page of a row's), `pageKind` the kind of that row (null for the seat) */
export default function TaskBar({ t, screen = SCREEN_TASKS, pageKind = null }) {
  const barRef = useRef(null)
  const oneLine = useIsWide(barRef, COLUMNS_FROM_PX)
  const [helpOpen, setHelpOpen] = useState(false)
  const menu = useDisplayMenu()
  const { taskView, choose } = useSeats()
  // each view reads the help of its own
  const helpScreen = taskView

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
      <ViewBand t={t} kind={taskView} screen={screen} pageKind={pageKind} onShow={menu.show} />
      {menu.open && <ViewFace t={t} faceRef={menu.faceRef} kind={taskView} screen={screen} pageKind={pageKind} part={menu.part} />}
      {helpOpen && <HelpPanel t={t} screen={helpScreen} rows={helpRows(t, helpScreen)} />}
    </div>
  )
}
