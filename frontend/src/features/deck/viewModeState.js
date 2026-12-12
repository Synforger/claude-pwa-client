// What each calendar seat shows, kept above the seats so that a seat opened again shows what the operator chose in it: the calendar's
// events (`events`) or the days of the tasks (`tasks`: due days and deadlines of the goals, projects, tasks and subtasks). Held in memory only.

import { useCallback, useSyncExternalStore } from 'react'
import { createStore } from '../../state/_store.js'

export const EVENTS = 'events'
export const TASKS = 'tasks'

// The week opens on the calendar's events, the month on the days of the tasks.
const INITIAL = { week: EVENTS, month: TASKS }

const store = createStore(INITIAL, { name: 'deck-view-mode' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** The seat `seat` (`week` or `month`) shows `mode` from now on. */
export function setViewMode(seat, mode) {
  store.setState((prev) => ({ ...prev, [seat]: mode }))
}

/** Forget what was chosen (a test starts from the same place). */
export function resetViewMode() {
  store.setState(INITIAL)
}

/** → `[mode, setMode]` of the seat. */
export function useViewMode(seat) {
  const snapshot = useSyncExternalStore(subscribe, getSnapshot)
  const setMode = useCallback((mode) => setViewMode(seat, mode), [seat])
  return [snapshot[seat], setMode]
}
