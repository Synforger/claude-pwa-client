// What a page does with its view: the page opens with the view it saved (the kind, the filters and the choices of the face are put back), "save this view for this page" keeps the ones in force now,
// and "back to the first form" puts the choices the face starts from back, the kind of the seat and the four filters too. Used by the task seat and by the pages that show rows.

import { useEffect } from 'react'
import { chooseDisplay, getSnapshot as getDisplay } from '../displayState.js'
import { DEFAULT_OPEN_LEVELS } from '../boardData.js'
import { choose as chooseSeat, getSnapshot as getSeats } from '../seatState.js'
import { DEFAULT_CHOICE } from '../sortData.js'
import { chooseTreeOrder } from '../sortState.js'
import { NO_SPLIT } from '../splitScope.js'
import { chooseSplit, getSnapshot as getSplit } from '../splitState.js'
import { readSavedView, writeSavedView } from './viewStorage.js'
import { DEFAULT_TABLE_VIEW, TABLE, appliedOfSaved, savedViewOf } from './viewShape.js'

/** Put a view back: the kind, the filters, the choices. */
function apply({ kind, split, display }) {
  chooseSeat({ taskView: kind })
  chooseSplit({ ...NO_SPLIT, ...split })
  chooseDisplay(display)
}

/** Open the page with the view it saved, when it saved one (read once for a key; `pageKey` is null while no book has been read). */
export function useSavedView(pageKey) {
  useEffect(() => {
    if (!pageKey) return undefined
    const controller = new AbortController()
    readSavedView(pageKey, controller.signal).then((saved) => {
      const applied = controller.signal.aborted ? null : appliedOfSaved(saved)
      if (applied) apply(applied)
    })
    return () => controller.abort()
  }, [pageKey])
}

/** Keep the view in force as the page's. Throws `DeckApiError` when the backend refuses or does not answer. */
export function saveView(pageKey) {
  return writeSavedView(pageKey, savedViewOf({ kind: getSeats().taskView, split: getSplit(), display: getDisplay() }))
}

/** The first form: the table, no filter, the choices the face starts from. */
export function resetView() {
  chooseTreeOrder(DEFAULT_CHOICE.list_tree.order)
  apply({ kind: TABLE, split: NO_SPLIT, display: { ...DEFAULT_TABLE_VIEW, showSubtasks: false, openLevels: DEFAULT_OPEN_LEVELS } })
}
