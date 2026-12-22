// What a screen does with its view: it puts a preset back (the kind, the filters and the choices of the face), opens with the preset it chose as its default, keeps the view in force now as a preset, and goes back to
// the first form (the table of tasks, no filter, the choices the face starts from; a page of a row has the first form of its group). Used by the task seat, by the pages that show rows and by the face.

import { useEffect } from 'react'
import { chooseDisplay, getSnapshot as getDisplay } from '../displayState.js'
import { DEFAULT_OPEN_LEVELS } from '../boardData.js'
import { choose as chooseSeat, getSnapshot as getSeats } from '../seatState.js'
import { DEFAULT_CHOICE } from '../sortData.js'
import { chooseTreeOrder } from '../sortState.js'
import { NO_SPLIT } from '../splitScope.js'
import { chooseSplit, getSnapshot as getSplit } from '../splitState.js'
import { getSnapshot as getPresets, loadPresets, presetOf, savePreset } from './presetState.js'
import { appliedOfPreset, presetViewOf } from './presetShape.js'
import { DEFAULT_TABLE_VIEW, TABLE, viewForKind } from './viewShape.js'

/** Put a view back: the kind, the filters, the choices. */
export function applyForm({ kind, split, display }) {
  chooseSeat({ taskView: kind })
  chooseSplit({ ...NO_SPLIT, ...split })
  chooseDisplay(display)
}

/** Put a preset back. Nothing happens for a view that is not one. */
export function applyPreset(preset) {
  const applied = appliedOfPreset(preset.view)
  if (applied) applyForm(applied)
}

/** Put the preset a screen opens with back as that screen's own form: its filters and the choices of its face, but not its kind, so that a view the operator chose in the seat is not taken by a default that was kept in another one. */
export function applyDefaultPreset(preset) {
  const applied = appliedOfPreset(preset.view)
  if (applied) applyForm({ ...applied, kind: getSeats().taskView })
}

/** The screens whose default has been put back already in this window: the task seat opens with its default once, so that a seat opened again keeps what was chosen in it. */
const openedOnce = new Set()

/**
 * Open a screen with the preset it chose as its default (read from the backend; a screen with none opens as it is). `once`: only the first time in this window. A page of a row does not use this: it opens by `pages/usePageView.js`.
 * @param {string} screen `SCREEN_TASKS` or the turn's
 * @param {{ once?: boolean, apply?: (preset: object) => void }} [options] `apply` puts a preset of the screen back (the task seat's by default)
 */
export function useDefaultPreset(screen, { once = false, apply: put = applyPreset } = {}) {
  useEffect(() => {
    if (once && openedOnce.has(screen)) return undefined
    let stopped = false
    loadPresets().then(() => {
      if (stopped) return
      const state = getPresets()
      const name = state.defaults[screen]
      const preset = name ? presetOf(state, screen, name) : null
      if (once) openedOnce.add(screen)
      if (preset) put(preset)
    })
    return () => { stopped = true }
  }, [screen, once, put])
}

/** Forget which screens have opened with their default (a test starts from the same place). */
export function resetOpenedPresets() {
  openedOnce.clear()
}

/** Keep the view in force as a preset of `screen` under `name`. Throws `DeckApiError` when the backend refuses or does not answer. */
export function saveCurrentAs(screen, name) {
  const kind = getSeats().taskView
  return savePreset(screen, name, presetViewOf({ kind, split: getSplit(), display: viewForKind(getDisplay(), kind) }))
}

/** The first form of the seat: the table of tasks, no filter, the choices the face starts from. */
const SEAT_FIRST_FORM = Object.freeze({ kind: TABLE, split: NO_SPLIT, display: Object.freeze({ ...DEFAULT_TABLE_VIEW, showSubtasks: false, openLevels: DEFAULT_OPEN_LEVELS }) })

/** What gives the first form while a page of a row stands open (null: the seat's own). */
let firstFormOfPage = null

/** Name the first form a page of a row goes back to while it stands open (`null` when it is left). `provide` answers the form the page's group starts from. */
export function setPageFirstForm(provide) {
  firstFormOfPage = provide
}

/** Go back to the first form: the seat's, or the group's of the page that stands open. */
export function resetView() {
  chooseTreeOrder(DEFAULT_CHOICE.list_tree.order)
  applyForm(firstFormOfPage ? firstFormOfPage() : SEAT_FIRST_FORM)
}
