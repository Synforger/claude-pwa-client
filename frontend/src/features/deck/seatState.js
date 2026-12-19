// What the operator chose in the seats of the Deck screen, kept above the seats so that a seat opened again shows what was chosen in it:
// the seat that stands open (and, in the your-turn seat, whether the questions or the proposals show), which a row of a list can move to;
// in the task seat the view (list, kanban or gantt) and the tiers' rows; in the calendar seat the view (month, week or today) and the tiers' rows;
// and whether the 7-day outlook band stands open over both. Kept in the window only (`windowOnlyGet`): a reload of the window comes back to
// what it had chosen, and a window opened new starts from the first words. What the "Display"
// menu chooses (what rows show, what is open at first, the order) is kept on the device, in displayState.js.

import { useSyncExternalStore } from 'react'
import { createStore } from '../../state/_store.js'
import { windowOnlyGet, windowOnlySet } from '../../_common/storage.js'
import { FIRST_PANE, PANES } from './deckPanes.js'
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

const SEATS_KEY = 'cpc.deck.seats'

const isOneOf = (options, value) => options.includes(value)
const isText = (value) => typeof value === 'string' && value !== ''

/** What this window chose before it was read again, each value taken only when it has the right shape (else the first one). */
function remembered() {
  const saved = windowOnlyGet(SEATS_KEY, null)
  if (!saved || typeof saved !== 'object') return INITIAL
  return {
    pane: isOneOf(PANES.map((pane) => pane.id), saved.pane) ? saved.pane : INITIAL.pane,
    turnView: isOneOf([TURN_QUESTIONS, TURN_PROPOSALS], saved.turnView) ? saved.turnView : INITIAL.turnView,
    taskView: isOneOf([LIST, KANBAN, GANTT], saved.taskView) ? saved.taskView : INITIAL.taskView,
    scope: isText(saved.scope) ? saved.scope : INITIAL.scope,
    calendarView: isOneOf([WEEK, MONTH, TODAY], saved.calendarView) ? saved.calendarView : INITIAL.calendarView,
    calendarScope: isText(saved.calendarScope) ? saved.calendarScope : INITIAL.calendarScope,
    outlookOpen: typeof saved.outlookOpen === 'boolean' ? saved.outlookOpen : INITIAL.outlookOpen,
  }
}

const store = createStore(remembered(), { name: 'deck-seats' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Put `values` among the choices. */
export function choose(values) {
  const next = { ...store.getSnapshot(), ...values }
  store.setState(next)
  windowOnlySet(SEATS_KEY, next)
}

/** Move to the proposals of the your-turn seat. */
export const openProposals = () => choose({ pane: 'your_turn', turnView: TURN_PROPOSALS })

/** Forget what was chosen, in the seats and in the "Display" menu (a test starts from the same place). */
export function resetSeats() {
  store.setState(INITIAL)
  windowOnlySet(SEATS_KEY, INITIAL)
  resetDisplay()
}

/** → the choices of the seats and `choose`. */
export function useSeats() {
  const seats = useSyncExternalStore(subscribe, getSnapshot)
  return { ...seats, choose }
}
