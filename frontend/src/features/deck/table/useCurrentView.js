// The view of the task seat as the rows read it: the kind the bar shows and the choices of the face (displayState.js), in the form `RowsView` takes.

import { useDisplay } from '../displayState.js'
import { useSeats } from '../seatState.js'
import { viewForKind } from './viewShape.js'

/** @returns {{ kind: string } & ReturnType<typeof import('./viewShape.js').readTableView>} */
export function useCurrentView() {
  const { taskView } = useSeats()
  const { rowKind, closedMode, showCancelled, showProvisional, showRequests, labelSplit, showLoose, insideOrder, labelOrder, columns, tableSort, tableGroup } = viewForKind(useDisplay(), taskView)
  return { kind: taskView, rowKind, closedMode, showCancelled, showProvisional, showRequests, labelSplit, showLoose, insideOrder, labelOrder, columns, tableSort, tableGroup }
}
