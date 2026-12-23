// What the operator chose for the order of the tree of the task seat (the kanban and the gantt draw their brothers by it; "your turn" and the task table have their own choices, displayState.js). It is kept on this device
// (`lsGet`, as the split of splitState.js is), so a reload starts from what was chosen. A value that is not one the tree offers (an older value) is read as its own start (sortData.js). Read through `useSortState`
// and written by the face of the table (table/ViewFaceParts.jsx).

import { useSyncExternalStore } from 'react'
import { LS_DECK_SORT } from '../../_common/constants.js'
import { lsGet, lsRemove, lsSet } from '../../_common/storage.js'
import { createStore } from '../../state/_store.js'
import { layered } from './viewLayer.js'
import { DEFAULT_CHOICE, validChoice } from './sortData.js'

const isRecord = (value) => !!value && typeof value === 'object' && !Array.isArray(value)

/** What the device remembers, taken only when it has the right shape (a broken or older value starts from the first one). */
function remembered() {
  const saved = lsGet(LS_DECK_SORT, null)
  const given = isRecord(saved) && isRecord(saved.list_tree) ? saved.list_tree : null
  return { list_tree: validChoice(given) }
}

// the order of the brothers is the choice a page of a row has its own of (viewLayer.js)
const store = layered(createStore(remembered(), { name: 'deck-sort' }), ['list_tree'])

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Put the order of the tree (the one the kanban and the gantt draw their brothers by) among the choices and keep it on the device. A value the tree does not offer is read as its start. */
export function chooseTreeOrder(order) {
  const next = { ...store.getSnapshot(), list_tree: validChoice({ order }) }
  store.setState(next)
  if (!store.isLayered()) lsSet(LS_DECK_SORT, next)
}

/** Forget what was chosen, on the device too (a test starts from the same place). */
export function resetSort() {
  lsRemove(LS_DECK_SORT)
  store.setState({ list_tree: { ...DEFAULT_CHOICE.list_tree } })
}

/** → what is kept (for the screens that read the tree's order). */
export const useSortState = () => useSyncExternalStore(subscribe, getSnapshot)
