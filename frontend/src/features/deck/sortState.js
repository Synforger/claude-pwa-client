// What the operator chose for the order and the headings of the screens that have them: the tree of the task seat (its order only: the kanban and the gantt draw their brothers by it too)
// and the proposals ("your turn" and the task table have their own choices, displayState.js). A screen has its own choice, kept on this device (`lsGet`, as the split of splitState.js is), so a reload starts from what was chosen.
// A value that is not one the screen offers (an older value, another screen's) is read as the screen's own start (sortData.js). Read by the screens through `useSort` and written by SortMenu.jsx.

import { useSyncExternalStore } from 'react'
import { LS_DECK_SORT } from '../../_common/constants.js'
import { lsGet, lsRemove, lsSet } from '../../_common/storage.js'
import { createStore } from '../../state/_store.js'
import { layered } from './viewLayer.js'
import { DEFAULT_CHOICE, LIST, PROPOSALS, validChoice } from './sortData.js'

/** The surface a screen's choice is kept under. */
const SURFACE_OF = { [LIST]: 'list_tree', [PROPOSALS]: PROPOSALS }
const SCREEN_OF = { list_tree: LIST, proposals: PROPOSALS }

const isRecord = (value) => !!value && typeof value === 'object' && !Array.isArray(value)

/** What the device remembers, each part taken only when it has the right shape (a broken or older value starts from the first one). */
function remembered() {
  const saved = lsGet(LS_DECK_SORT, null)
  const given = isRecord(saved) ? saved : {}
  return Object.fromEntries(Object.keys(SCREEN_OF).map((surface) => [surface, validChoice(SCREEN_OF[surface], surface, isRecord(given[surface]) ? given[surface] : null)]))
}

// the order of the brothers is the choice a page of a row has its own of (viewLayer.js); the proposals' stays as it is
const store = layered(createStore(remembered(), { name: 'deck-sort' }), ['list_tree'])

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

const keep = (next) => {
  store.setState(next)
  if (!store.isLayered()) lsSet(LS_DECK_SORT, next)
}

/** The choice a screen is read by now: `{ order, group }`. */
export const choiceOf = (screen, state = store.getSnapshot()) => ({ ...state[SURFACE_OF[screen]] })

/** Put `values` (`order`, `group`) among a screen's choices and keep them on the device. A value the screen does not offer is left as it was. */
export function chooseSort(screen, values) {
  const state = store.getSnapshot()
  const surface = SURFACE_OF[screen]
  keep({ ...state, [surface]: validChoice(screen, surface, { ...state[surface], ...(values.order ? { order: values.order } : {}), ...(values.group ? { group: values.group } : {}) }) })
}

/** Put the order of the tree (the one the kanban and the gantt draw their brothers by) among the choices. */
export const chooseTreeOrder = (order) => chooseSort(LIST, { order })

/** Forget what was chosen, on the device too (a test starts from the same place). */
export function resetSort() {
  lsRemove(LS_DECK_SORT)
  store.setState(Object.fromEntries(Object.keys(SCREEN_OF).map((surface) => [surface, { ...DEFAULT_CHOICE[surface] }])))
}

/** → everything that is kept: the choice of each surface (for the screens that read the tree's order). */
export const useSortState = () => useSyncExternalStore(subscribe, getSnapshot)

/** → the choice of a screen (`order`, `group`) and `choose` to change it. */
export function useSort(screen) {
  const state = useSyncExternalStore(subscribe, getSnapshot)
  return { ...choiceOf(screen, state), choose: (values) => chooseSort(screen, values) }
}
