// What the sheet over the Deck screen holds: the row or the event that was pressed, or nothing while it is shut. A row is named by its book and id (the
// sheet reads it from the board, so a change the channel brings shows in the open sheet); an event of a calendar is held whole, as the calendar read gave it.
// Called by the rows, cards, bars and events that open it, and by `DeckSheet.jsx`.

import { openPreferringApp } from '../../_common/appLink.js'
import { createStore } from '../../state/_store.js'

const store = createStore({ target: null }, { name: 'deck-sheet' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Open the sheet of a row of a book. */
export const openRowSheet = (book, id) => store.setState({ target: { kind: 'row', book, id } })

/**
 * Open a row where it is kept: the sheet over this screen for a row of this machine, and for a row of another machine (it has `machine` and `open_url`) its page in that
 * machine's client, in the iPhone app when it is installed and else in a new window (`openPreferringApp`; the sheet reads the row from this machine's board, which does not hold it).
 * @param {{ book: string, id: number, machine?: string | null, open_url?: string | null, openUrl?: string | null }} row
 */
export function openRow(row) {
  const there = row.machine ? row.open_url || row.openUrl : null
  if (there) openPreferringApp(there)
  else openRowSheet(row.book, row.id)
}

/** Open the sheet of an event of a calendar (`{ id, book, title, start, end, all_day, color }`, as `GET /deck/operator/calendar` gives it). */
export const openEventSheet = (event) => store.setState({ target: { kind: 'event', event } })

export const closeSheet = () => store.setState({ target: null })
