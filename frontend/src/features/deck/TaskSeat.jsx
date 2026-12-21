// The task seat: the bar every task view shares, the 7-day outlook band, and the rows as the bar's view says (RowsView.jsx: the table, the tree, the kanban or the gantt). The seat is the page of every
// book the split lets through, and it opens with the view that page saved (table/useViewPage.js).

import { useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from './boardState.js'
import OutlookBand from './OutlookBand.jsx'
import { useSplit } from './splitState.js'
import TaskBar from './TaskBar.jsx'
import RowsView from './table/RowsView.jsx'
import { useCurrentView } from './table/useCurrentView.js'
import { useSavedView } from './table/useViewPage.js'
import { EVERY_BOOK } from './table/viewShape.js'
import { seatPageKey } from './table/viewStorage.js'

export default function TaskSeat() {
  const t = useT()
  const view = useCurrentView()
  const { split } = useSplit()
  // The views read the board when they open; the seat only looks at what they have read.
  const { loaded, outlook, outlookFailed } = useSyncExternalStore(subscribe, getSnapshot)
  useSavedView(seatPageKey(split))

  return (
    <div className="deck-seat" data-testid="deck-task-seat">
      <TaskBar t={t} />
      <OutlookBand outlook={outlook} failed={loaded && outlookFailed} t={t} />
      <RowsView scope={EVERY_BOOK} view={view} />
    </div>
  )
}
