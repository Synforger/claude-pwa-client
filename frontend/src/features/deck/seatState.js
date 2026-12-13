// What the operator chose in the seats of the Deck screen, kept above the seats so that a seat opened again shows what was chosen in it:
// in the task seat the view (list, kanban or gantt), the tiers' rows, the order and whether done and cancelled rows show;
// whether the kanban shows the subtasks as cards too; the choice whether provisional rows show stands for both seats; in the calendar seat
// the view (month, week or today) and the tiers' rows; and whether the 7-day outlook band stands open over both. Held in memory only, so a reload starts from the first words.

import { useSyncExternalStore } from 'react'
import { createStore } from '../../state/_store.js'

export const LIST = 'list'
export const KANBAN = 'kanban'
export const GANTT = 'gantt'
export const WEEK = 'week'
export const MONTH = 'month'
export const TODAY = 'today'
/** The scope that shows every row, and the scope that shows the rows given to the operator; any other scope is a tier's id. */
export const ALL = 'all'
export const YOU = 'you'
/** The order of the hand (the places the operator gave) and the order of what to do first (the backend's one order). */
export const HAND = 'hand'
export const PRIORITY = 'priority'

const INITIAL = { taskView: LIST, scope: ALL, order: HAND, showClosed: false, showProvisional: false, showSubtasks: false, calendarView: WEEK, calendarScope: ALL, outlookOpen: true }

const store = createStore(INITIAL, { name: 'deck-seats' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Put `values` among the choices. */
export const choose = (values) => store.setState((prev) => ({ ...prev, ...values }))

/** Forget what was chosen (a test starts from the same place). */
export function resetSeats() {
  store.setState(INITIAL)
}

/** → the choices of the seats and `choose`. */
export function useSeats() {
  const seats = useSyncExternalStore(subscribe, getSnapshot)
  return { ...seats, choose }
}
