// The view of the task seat as the rows read it: the kind the bar shows and the choices of the face (displayState.js), in the form `RowsView` takes.

import { useDisplay } from '../displayState.js'
import { useSeats } from '../seatState.js'

/** @returns {{ kind: string } & ReturnType<typeof import('./viewShape.js').readTableView>} */
export function useCurrentView() {
  const { taskView } = useSeats()
  const { closedMode, showCancelled, showProvisional, showRequests, hiddenColumns, tableSort, tableGroup } = useDisplay()
  return { kind: taskView, closedMode, showCancelled, showProvisional, showRequests, hiddenColumns, tableSort, tableGroup }
}
