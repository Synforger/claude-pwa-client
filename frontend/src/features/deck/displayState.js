// What the operator chose in the "Display" menu of the bars of the task seat and the calendar seat: whether done and cancelled rows show,
// whether provisional rows show (one value for both seats), whether the kanban shows the subtasks as cards, the order of the rows, and which kinds
// of row are open at first (`openLevels`, see boardData.js). Unlike the choices of seatState.js, these are kept on this device, so a reload
// starts from what was chosen. Read by the three task views, the calendar seat and the bars.

import { useSyncExternalStore } from 'react'
import { LS_DECK_DISPLAY } from '../../_common/constants.js'
import { lsGet, lsRemove, lsSet } from '../../_common/storage.js'
import { createStore } from '../../state/_store.js'
import { DEFAULT_OPEN_LEVELS } from './boardData.js'

/** The order of the hand (the places the operator gave) and the order of what to do first (the backend's one order). */
export const HAND = 'hand'
export const PRIORITY = 'priority'
const ORDERS = [HAND, PRIORITY]

const INITIAL = { showClosed: false, showProvisional: false, showSubtasks: false, order: HAND, openLevels: DEFAULT_OPEN_LEVELS }

const isTrue = (value) => value === true

/** What the device remembers, each value taken only when it has the right shape (a broken or older value starts from the first one). */
function remembered() {
  const saved = lsGet(LS_DECK_DISPLAY, null)
  if (!saved || typeof saved !== 'object') return INITIAL
  const openLevels = Object.fromEntries(Object.entries(DEFAULT_OPEN_LEVELS).map(([kind, open]) => [kind, typeof saved.openLevels?.[kind] === 'boolean' ? saved.openLevels[kind] : open]))
  return {
    showClosed: isTrue(saved.showClosed),
    showProvisional: isTrue(saved.showProvisional),
    showSubtasks: isTrue(saved.showSubtasks),
    order: ORDERS.includes(saved.order) ? saved.order : HAND,
    openLevels,
  }
}

const store = createStore(remembered(), { name: 'deck-display' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Put `values` among the choices and keep them on the device. */
export function chooseDisplay(values) {
  const next = { ...store.getSnapshot(), ...values }
  store.setState(next)
  lsSet(LS_DECK_DISPLAY, next)
}

/** Open (or fold) one kind of row at first: `kind` is a key of `openLevels`. */
export const chooseOpen = (kind, open) => chooseDisplay({ openLevels: { ...store.getSnapshot().openLevels, [kind]: open } })

/** Forget what was chosen, on the device too (a test starts from the same place). */
export function resetDisplay() {
  lsRemove(LS_DECK_DISPLAY)
  store.setState(INITIAL)
}

/** → the choices of the menu, `choose` and `chooseOpen`. */
export function useDisplay() {
  const display = useSyncExternalStore(subscribe, getSnapshot)
  return { ...display, choose: chooseDisplay, chooseOpen }
}
