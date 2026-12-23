// What the operator chose in the three steps every screen of Deck is split by (machine, company or personal, tier: see splitScope.js). One choice for all
// the screens (your turn, the proposals, the list, the kanban, the gantt, the calendar), so a screen opened after another shows the same part. Kept on this
// device (`lsGet`), so a reload and a window opened new start from what was chosen. Read by the screens through `useSplit`, which drops the steps the screen has no
// choice for (`splitInForce`), and written by SplitBar.jsx.

import { useMemo, useSyncExternalStore } from 'react'
import { LS_DECK_SPLIT } from '../../_common/constants.js'
import { lsGet, lsRemove, lsSet } from '../../_common/storage.js'
import { createStore } from '../../state/_store.js'
import { getSnapshot as getBoardSnapshot, subscribe as subscribeBoard } from './boardState.js'
import { getSnapshot as getDeckSnapshot, subscribe as subscribeDeck } from './deckState.js'
import { layered } from './viewLayer.js'
import { NO_SPLIT, readSplit, splitInForce, splitOffers } from './splitScope.js'

const store = layered(createStore(readSplit(lsGet(LS_DECK_SPLIT, null)), { name: 'deck-split' }))

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Put `values` among the choices and keep them on the device. */
export function chooseSplit(values) {
  const next = { ...store.getSnapshot(), ...values }
  store.setState(next)
  if (!store.isLayered()) lsSet(LS_DECK_SPLIT, next)
}

/** Forget what was chosen, on the device too (a test starts from the same place). */
export function resetSplit() {
  lsRemove(LS_DECK_SPLIT)
  store.setState(NO_SPLIT)
}

/** → `split`: what the steps chose, as the screen reads it; `offers`: which of the machine and books steps the screen has a choice for (null before a picture is read); `choose` to change what was chosen. */
export function useSplit() {
  const chosen = useSyncExternalStore(subscribe, getSnapshot)
  const offers = splitOffers(useSyncExternalStore(subscribeBoard, getBoardSnapshot), useSyncExternalStore(subscribeDeck, getDeckSnapshot))
  // a new object only when what is read changes: the screens memoize on it
  const hasMachines = offers?.machine
  const hasKinds = offers?.kind
  const split = useMemo(() => splitInForce(chosen, hasMachines === undefined ? null : { machine: hasMachines, kind: hasKinds }), [chosen, hasMachines, hasKinds])
  return { split, offers, choose: chooseSplit }
}
