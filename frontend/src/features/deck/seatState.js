// What the operator chose in the seats of the Deck screen, kept above the seats so that a seat opened again shows what was chosen in it:
// the seat that stands open (and, in the your-turn seat, whether the questions or the proposals show), which a row of a list can move to;
// in the task seat the view (list, kanban or gantt), the tiers' rows, the order and whether done and cancelled rows show;
// whether the kanban shows the subtasks as cards too; the choice whether provisional rows show stands for both seats; in the calendar seat
// the view (month, week or today) and the tiers' rows; and whether the 7-day outlook band stands open over both. Held in memory only, so a reload starts from the first words.

import { useSyncExternalStore } from 'react'
import { createStore } from '../../state/_store.js'
import { FIRST_PANE } from './deckPanes.js'

export const LIST = 'list'
export const KANBAN = 'kanban'
export const GANTT = 'gantt'
export const WEEK = 'week'
export const MONTH = 'month'
export const TODAY = 'today'
/** The scope that shows every row; any other scope is a tier's id (the rows of that tier and the tiers below it). */
export const ALL = 'all'
/** The order of the hand (the places the operator gave) and the order of what to do first (the backend's one order). */
export const HAND = 'hand'
export const PRIORITY = 'priority'

/** The two things the your-turn seat switches between. */
export const TURN_QUESTIONS = 'questions'
export const TURN_PROPOSALS = 'proposals'

const INITIAL = { pane: FIRST_PANE, turnView: TURN_QUESTIONS, taskView: LIST, scope: ALL, order: HAND, showClosed: false, showProvisional: false, showSubtasks: false, calendarView: WEEK, calendarScope: ALL, outlookOpen: true }

const store = createStore(INITIAL, { name: 'deck-seats' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Put `values` among the choices. */
export const choose = (values) => store.setState((prev) => ({ ...prev, ...values }))

/** Move to the proposals of the your-turn seat. */
export const openProposals = () => choose({ pane: 'your_turn', turnView: TURN_PROPOSALS })

/** Forget what was chosen (a test starts from the same place). */
export function resetSeats() {
  store.setState(INITIAL)
}

/** → the choices of the seats and `choose`. */
export function useSeats() {
  const seats = useSyncExternalStore(subscribe, getSnapshot)
  return { ...seats, choose }
}
