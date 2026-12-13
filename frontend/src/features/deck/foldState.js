// The folds of the rows that the list, the kanban and the gantt share: which rows the operator pressed open or shut, kept above the screens so
// that a row folded in one stands folded in the others, and in the seat opened again. A row not pressed is open by its kind, as the "Display" menu chose (`isOpen`). Held in
// memory only.

import { useSyncExternalStore } from 'react'
import { createStore } from '../../state/_store.js'
import { foldKey, isOpen } from './boardData.js'
import { getSnapshot as getDisplay } from './displayState.js'

const store = createStore({ pressed: new Map() }, { name: 'deck-folds' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Press the fold of `item`: its children are shown when they were folded, folded when they were shown. */
export function toggleFold(item) {
  store.setState(({ pressed }) => ({ pressed: new Map(pressed).set(foldKey(item), !isOpen(item, pressed, getDisplay().openLevels)) }))
}

/** Forget every press (a test starts from the same place). */
export function resetFolds() {
  store.setState({ pressed: new Map() })
}

/** → `{ pressed, toggle }`: the pressed folds (key → open) and the step that presses one. */
export function useFolds() {
  const { pressed } = useSyncExternalStore(subscribe, getSnapshot)
  return { pressed, toggle: toggleFold }
}
