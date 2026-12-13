// What the operator chose in the seats of the Deck screen, kept above the seats so that a seat opened again shows what was chosen in it:
// the seat that stands open (and, in the your-turn seat, whether the questions or the proposals show), which a row of a list can move to;
// in the task seat the view (list, kanban or gantt) and the tiers' rows; in the calendar seat the view (month, week or today) and the tiers' rows;
// and whether the 7-day outlook band stands open over both. Held in memory only, so a reload starts from the first words. What the "Display"
// menu chooses (what rows show, what is open at first, the order) is kept on the device, in displayState.js.

import { useSyncExternalStore } from 'react'
import { createStore } from '../../state/_store.js'
import { FIRST_PANE } from './deckPanes.js'
import { resetDisplay } from './displayState.js'

export const LIST = 'list'
export const KANBAN = 'kanban'
export const GANTT = 'gantt'
export const WEEK = 'week'
export const MONTH = 'month'
export const TODAY = 'today'
/** The scope that shows every row; any other scope is a tier's id (the rows of that tier and the tiers below it). */
export const ALL = 'all'
/** The two things the your-turn seat switches between. */
export const TURN_QUESTIONS = 'questions'
export const TURN_PROPOSALS = 'proposals'

const INITIAL = { pane: FIRST_PANE, turnView: TURN_QUESTIONS, taskView: LIST, scope: ALL, calendarView: WEEK, calendarScope: ALL, outlookOpen: true }

const store = createStore(INITIAL, { name: 'deck-seats' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Put `values` among the choices. */
export const choose = (values) => store.setState((prev) => ({ ...prev, ...values }))

/** Move to the proposals of the your-turn seat. */
export const openProposals = () => choose({ pane: 'your_turn', turnView: TURN_PROPOSALS })

/** Forget what was chosen, in the seats and in the "Display" menu (a test starts from the same place). */
export function resetSeats() {
  store.setState(INITIAL)
  resetDisplay()
}

/** → the choices of the seats and `choose`. */
export function useSeats() {
  const seats = useSyncExternalStore(subscribe, getSnapshot)
  return { ...seats, choose }
}
