// Which end of a list of times the operator reads first, for each list that has the switch "newest first ⇅" at its heading (the work done on a row and its history in the sheet, the timeline and the questions of a page, the proposals):
// `newest` or `oldest`, each list with the one it starts with. Kept on this device, so the choice stays after a reload. Read by the lists and by the switch.

import { useSyncExternalStore } from 'react'
import { LS_DECK_LIST_ORDER } from '../../_common/constants.js'
import { lsGet, lsSet } from '../../_common/storage.js'
import { createStore } from '../../state/_store.js'

export const NEWEST = 'newest'
export const OLDEST = 'oldest'

/** The lists that have the switch, each with the order it starts with. */
export const FIRST_ORDER = Object.freeze({
  sheet_notes: NEWEST,
  sheet_record: NEWEST,
  page_timeline: NEWEST,
  page_questions: NEWEST,
  proposals: OLDEST,
})

/** What the device remembers: an order of a list taken only when it is one of the two. */
function remembered() {
  const saved = lsGet(LS_DECK_LIST_ORDER, null)
  const given = saved && typeof saved === 'object' ? saved : {}
  return Object.fromEntries(Object.keys(FIRST_ORDER).map((list) => [list, given[list] === NEWEST || given[list] === OLDEST ? given[list] : FIRST_ORDER[list]]))
}

const store = createStore(remembered(), { name: 'deck-list-order' })

/** Turn the order of a list round and keep it on the device. */
export function turnListOrder(list) {
  const next = { ...store.getSnapshot(), [list]: store.getSnapshot()[list] === NEWEST ? OLDEST : NEWEST }
  store.setState(next)
  lsSet(LS_DECK_LIST_ORDER, next)
}

/** Forget what was chosen (a test starts from the same place). */
export function resetListOrder() {
  store.setState(Object.fromEntries(Object.entries(FIRST_ORDER)))
  lsSet(LS_DECK_LIST_ORDER, FIRST_ORDER)
}

/** → the order of a list, `newest` or `oldest`. */
export function useListOrder(list) {
  return useSyncExternalStore(store.subscribe, () => store.getSnapshot()[list])
}

/** The entries of a list in the order it is read: `entries` stand with the `natural` end first, and are turned round when the order asks for the other end. */
export const inListOrder = (entries, order, natural) => (order === natural ? entries : [...entries].reverse())
