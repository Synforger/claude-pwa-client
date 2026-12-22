// How a page of a row opens and keeps its view: the page stands its own copy over the stores the views read (`viewLayer.js`), so that what it chooses does not move the task seat, and opens the group it is in ("the kind of
// page × the view") with, in this order, the preset that group chose as its default, the form the device saw it in last, or the first form of the group (`pageGroup.js`). The view the kind of page was seen in last
// is the one it opens in. What the page chooses afterwards is kept for its group on the device (`pageMemory.js`), and a change of the view inside the page opens the group of the new view. Used by `PageRowsView.jsx`.

import { useEffect, useLayoutEffect, useRef } from 'react'
import { getSnapshot as getDisplay, subscribe as subscribeDisplay } from '../displayState.js'
import { getSnapshot as getSeats, subscribe as subscribeSeats, useSeats } from '../seatState.js'
import { getSnapshot as getSplit, subscribe as subscribeSplit } from '../splitState.js'
import { appliedOfPreset } from '../table/presetShape.js'
import { getSnapshot as getPresets, loadPresets, presetOf } from '../table/presetState.js'
import { applyForm, setPageFirstForm } from '../table/useViewPage.js'
import { TABLE, viewForKind } from '../table/viewShape.js'
import { popLayers, pushLayers } from '../viewLayer.js'
import { firstFormOf, pageScreenOf } from './pageGroup.js'
import { lastFormOf, lastViewOf, rememberForm, rememberView } from './pageMemory.js'

/** The form the preset a group chose as its default keeps, null when it chose none (or the presets are not read yet). */
function defaultFormOf(screen) {
  const state = getPresets()
  const name = state.defaults[screen]
  const preset = name ? presetOf(state, screen, name) : null
  return preset ? appliedOfPreset(preset.view) : null
}

/** The view in force now, in the form a preset keeps it. */
function currentForm() {
  const kind = getSeats().taskView
  return { kind, split: getSplit(), display: viewForKind(getDisplay(), kind) }
}

/** Whether a form is being put back: the stores change one after the other, and what stands between is not a form the page was seen in. */
let isPuttingBack = false

/** Put a form back as the form of a group (its view is the kind, whatever the form kept). */
function putBack(form, view) {
  isPuttingBack = true
  try {
    applyForm({ ...form, kind: view })
  } finally {
    isPuttingBack = false
  }
}

/** Open a group: its default preset, else the form last seen, else its first form. `isCurrent` says whether the page still stands in this group once the presets are read. */
function openGroup(pageKind, view, isCurrent) {
  const screen = pageScreenOf(pageKind, view)
  putBack(defaultFormOf(screen) ?? lastFormOf(pageKind, view) ?? firstFormOf(pageKind, view), view)
  if (getPresets().loaded) return
  loadPresets().then(() => {
    const chosen = isCurrent() ? defaultFormOf(screen) : null
    if (chosen) putBack(chosen, view)
  })
}

/** @param {{ kind: string, book: string, id: number }} page the page that stands open (a theme's `goal`, a `project` or a `milestone`) */
export function usePageView(page) {
  const { taskView } = useSeats()
  const standing = useRef(null)
  const key = `${page.kind}:${page.book}:${page.id}`

  // a layout effect, so that the layer and the group's form stand before the page is drawn once
  useLayoutEffect(() => {
    const group = { pageKind: page.kind, view: lastViewOf(page.kind) ?? TABLE }
    standing.current = group
    pushLayers()
    setPageFirstForm(() => firstFormOf(group.pageKind, group.view))
    openGroup(group.pageKind, group.view, () => standing.current === group && group.view === getSeats().taskView)
    return () => {
      standing.current = null
      setPageFirstForm(null)
      popLayers()
    }
  }, [key, page.kind])

  // the operator changed the view inside the page: the page goes to the group of that view
  useEffect(() => {
    const group = standing.current
    // the view is read from the store: the render this runs for may be older than the form the page just opened in
    const view = getSeats().taskView
    if (!group || view === group.view) return
    group.view = view
    rememberView(group.pageKind, view)
    openGroup(group.pageKind, view, () => standing.current === group && group.view === getSeats().taskView)
  }, [taskView])

  // what is chosen in the page is the form its group was last seen in
  useEffect(() => {
    const keep = () => {
      const group = standing.current
      // a view that was just chosen is not the group's yet: the group of the new view opens first
      if (!group || isPuttingBack || getSeats().taskView !== group.view) return
      rememberForm(group.pageKind, group.view, currentForm())
    }
    const stops = [subscribeSeats(keep), subscribeDisplay(keep), subscribeSplit(keep)]
    return () => stops.forEach((stop) => stop())
  }, [])
  return { screen: pageScreenOf(page.kind, taskView) }
}
