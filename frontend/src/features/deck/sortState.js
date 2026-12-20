// What the operator chose for the order, the headings and the shape (tree or flat) of the three screens that have them: the list, "your turn" (its questions) and the proposals. A
// screen has its own choice, kept on this device (`lsGet`, as the split of splitState.js is), so a reload starts from what was chosen. The list keeps one choice for its tree and one
// for its flat form (an order of the tree holds among brothers, one of the flat form over the whole), and the shape it shows. A value that is not one the screen offers (an older
// value, another screen's) is read as the screen's own start (sortData.js). Read by the screens through `useSort` and written by SortMenu.jsx.

import { useSyncExternalStore } from 'react'
import { LS_DECK_SORT } from '../../_common/constants.js'
import { lsGet, lsRemove, lsSet } from '../../_common/storage.js'
import { createStore } from '../../state/_store.js'
import { DEFAULT_CHOICE, FLAT, LIST, PROPOSALS, TREE, TURN, validChoice } from './sortData.js'

/** The surface a screen's choice is kept under: the list has one for each shape. */
const SURFACE_OF = { [LIST]: (shape) => (shape === FLAT ? 'list_flat' : 'list_tree'), [TURN]: () => TURN, [PROPOSALS]: () => PROPOSALS }
const SCREEN_OF = { list_tree: LIST, list_flat: LIST, turn: TURN, proposals: PROPOSALS }

const isRecord = (value) => !!value && typeof value === 'object' && !Array.isArray(value)

/** What the device remembers, each part taken only when it has the right shape (a broken or older value starts from the first one). */
function remembered() {
  const saved = lsGet(LS_DECK_SORT, null)
  const given = isRecord(saved) ? saved : {}
  return {
    shape: given.shape === FLAT ? FLAT : TREE,
    ...Object.fromEntries(Object.keys(SCREEN_OF).map((surface) => [surface, validChoice(SCREEN_OF[surface], surface, isRecord(given[surface]) ? given[surface] : null)])),
  }
}

const store = createStore(remembered(), { name: 'deck-sort' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

const keep = (next) => {
  store.setState(next)
  lsSet(LS_DECK_SORT, next)
}

/** The surface of a screen now: the screen's, and for the list the one of the shape it shows. */
export const surfaceOf = (screen, state = store.getSnapshot()) => SURFACE_OF[screen](state.shape)

/** The choice a screen is read by now: `{ order, group }`, with the shape for the list. */
export function choiceOf(screen, state = store.getSnapshot()) {
  return { ...state[surfaceOf(screen, state)], ...(screen === LIST ? { shape: state.shape } : {}) }
}

/** Put `values` (`order`, `group`, and for the list `shape`) among a screen's choices and keep them on the device. A value the screen does not offer is left as it was. */
export function chooseSort(screen, values) {
  const state = store.getSnapshot()
  const shape = screen === LIST && (values.shape === TREE || values.shape === FLAT) ? values.shape : state.shape
  const surface = surfaceOf(screen, { ...state, shape })
  const next = validChoice(screen, surface, { ...state[surface], ...(values.order ? { order: values.order } : {}), ...(values.group ? { group: values.group } : {}) })
  keep({ ...state, shape, [surface]: next })
}

/** Put the order of the tree (the one the kanban and the gantt draw their brothers by) among the choices, whichever shape the list shows. */
export function chooseTreeOrder(order) {
  const state = store.getSnapshot()
  keep({ ...state, list_tree: validChoice(LIST, 'list_tree', { ...state.list_tree, order }) })
}

/** Forget what was chosen, on the device too (a test starts from the same place). */
export function resetSort() {
  lsRemove(LS_DECK_SORT)
  store.setState({ shape: TREE, ...Object.fromEntries(Object.keys(SCREEN_OF).map((surface) => [surface, { ...DEFAULT_CHOICE[surface] }])) })
}

/** → everything that is kept: the shape of the list and the choice of each surface (for the screens that read the tree's order whatever shape the list shows). */
export const useSortState = () => useSyncExternalStore(subscribe, getSnapshot)

/** → the choice of a screen (`order`, `group`, and for the list `shape`) and `choose` to change it. */
export function useSort(screen) {
  const state = useSyncExternalStore(subscribe, getSnapshot)
  return { ...choiceOf(screen, state), choose: (values) => chooseSort(screen, values) }
}
