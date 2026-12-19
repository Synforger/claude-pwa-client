// What the sheet over the Deck screen holds: the row or the event that was pressed, or nothing while it is shut. A row is named by its book and id (the
// sheet reads it from the board, so a change the channel brings shows in the open sheet); an event of a calendar is held whole, as the calendar read gave it.
// Called by the rows, cards, bars and events that open it, and by `DeckSheet.jsx`.

import { createStore } from '../../state/_store.js'

const store = createStore({ target: null }, { name: 'deck-sheet' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Open the sheet of a row of a book. */
export const openRowSheet = (book, id) => store.setState({ target: { kind: 'row', book, id } })

/** Open the sheet of an event of a calendar (`{ id, book, title, start, end, all_day, color }`, as `GET /deck/operator/calendar` gives it). */
export const openEventSheet = (event) => store.setState({ target: { kind: 'event', event } })

export const closeSheet = () => store.setState({ target: null })
