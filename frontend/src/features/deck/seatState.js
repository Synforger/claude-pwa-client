// What the operator chose in the seats of the Deck screen, kept above the seats so that a seat opened again shows what was chosen in it:
// the seat that stands open (and, in the your-turn seat, which of its four groups shows), which a row of a list can move to;
// in the task seat the view (table, kanban or gantt); in the calendar seat the view (month, week or today);
// and whether the 7-day outlook band stands open over both. Kept in the window only (`windowOnlyGet`): a reload of the window comes back to
// what it had chosen, and a window opened new starts from the first words. What the "Display"
// menu chooses (what rows show, what is open at first, the order) is kept on the device, in displayState.js, and so is the split every screen shares
// (machine, company or personal, tier), in splitState.js.

import { useSyncExternalStore } from 'react'
import { createStore } from '../../state/_store.js'
import { layered } from './viewLayer.js'
import { windowOnlyGet, windowOnlySet } from '../../_common/storage.js'
import { FIRST_PANE, PANES } from './deckPanes.js'
import { resetDisplay } from './displayState.js'
import { resetSplit } from './splitState.js'
import { GANTT, KANBAN, KINDS, TABLE } from './table/viewShape.js'

export { GANTT, KANBAN, TABLE }
export const WEEK = 'week'
export const MONTH = 'month'
export const TODAY = 'today'
/** The four groups the your-turn seat switches between: what to answer, what to do, what to pass or take back, and what to look at. */
export const TURN_QUESTIONS = 'questions'
export const TURN_DOS = 'dos'
export const TURN_PROPOSALS = 'proposals'
export const TURN_WATCH = 'watch'
export const TURN_VIEWS = [TURN_QUESTIONS, TURN_DOS, TURN_PROPOSALS, TURN_WATCH]

const INITIAL = { pane: FIRST_PANE, turnView: TURN_QUESTIONS, taskView: TABLE, calendarView: WEEK, outlookOpen: true }

const SEATS_KEY = 'cpc.deck.seats'

const isOneOf = (options, value) => options.includes(value)

/** What this window chose before it was read again, each value taken only when it has the right shape (else the first one). */
function remembered() {
  const saved = windowOnlyGet(SEATS_KEY, null)
  if (!saved || typeof saved !== 'object') return INITIAL
  return {
    pane: isOneOf(PANES.map((pane) => pane.id), saved.pane) ? saved.pane : INITIAL.pane,
    turnView: isOneOf(TURN_VIEWS, saved.turnView) ? saved.turnView : INITIAL.turnView,
    taskView: isOneOf(KINDS, saved.taskView) ? saved.taskView : INITIAL.taskView,
    calendarView: isOneOf([WEEK, MONTH, TODAY], saved.calendarView) ? saved.calendarView : INITIAL.calendarView,
    outlookOpen: typeof saved.outlookOpen === 'boolean' ? saved.outlookOpen : INITIAL.outlookOpen,
  }
}

// the view of the task seat is the choice a page of a row has its own of (viewLayer.js); the seat that stands open and the others go on the same way under a page
const store = layered(createStore(remembered(), { name: 'deck-seats' }), ['taskView'])

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Put `values` among the choices. */
export function choose(values) {
  const next = { ...store.getSnapshot(), ...values }
  store.setState(next)
  windowOnlySet(SEATS_KEY, store.baseSnapshot())
}

/** Move to the proposals of the your-turn seat. */
export const openProposals = () => choose({ pane: 'your_turn', turnView: TURN_PROPOSALS })

/** Forget what was chosen, in the seats, in the "Display" menu and in the split (a test starts from the same place). */
export function resetSeats() {
  store.setState(INITIAL)
  windowOnlySet(SEATS_KEY, INITIAL)
  resetDisplay()
  resetSplit()
}

/** → the choices of the seats and `choose`. */
export function useSeats() {
  const seats = useSyncExternalStore(subscribe, getSnapshot)
  return { ...seats, choose }
}
