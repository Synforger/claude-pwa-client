// The task seat: the bar every task view shares, the 7-day outlook band, and the view the bar has picked (the list, the kanban or the gantt).

import { useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from './boardState.js'
import GanttView from './GanttView.jsx'
import KanbanView from './KanbanView.jsx'
import ListView from './ListView.jsx'
import OutlookBand from './OutlookBand.jsx'
import { GANTT, KANBAN, useSeats } from './seatState.js'
import TaskBar from './TaskBar.jsx'

const VIEWS = { [KANBAN]: KanbanView, [GANTT]: GanttView }

export default function TaskSeat() {
  const t = useT()
  const { taskView } = useSeats()
  // The views read the board when they open; the seat only looks at what they have read.
  const { loaded, books, outlook, outlookFailed } = useSyncExternalStore(subscribe, getSnapshot)
  const View = VIEWS[taskView] || ListView

  return (
    <div className="deck-seat" data-testid="deck-task-seat">
      <TaskBar books={books} t={t} />
      <OutlookBand outlook={outlook} failed={loaded && outlookFailed} t={t} />
      <View />
    </div>
  )
}
