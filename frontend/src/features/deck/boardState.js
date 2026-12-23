// The picture of the rows the list, today and week screens keep (the truth is the notebook files behind the backend): every row of
// every book, the 7-day outlook, and the day the backend counts as today. One read fills all three screens; the steps that change
// the picture are here, and the read itself is in boardReader.js.

import { createStore } from '../../state/_store.js'
import { applyOrder } from './boardData.js'
import { resetAgentNames, takeAgentNames } from './agentNames.js'
import { kindsOf, peersOf } from './yourTurnData.js'

const INITIAL = {
  loaded: false,        // the first read of the rows has come back
  today: null,          // the day on the machine of the backend, YYYY-MM-DD
  books: [],            // [{ name, items, links, health_advice }] as the backend gives them
  outlook: null,        // { accounts, today } or null before the read (and when only the outlook could not be read)
  readFailure: null,    // the code of the failure of the last read of the rows, null after one that went through
  outlookFailed: false, // the outlook could not be read though the rows could
  machines: [],         // [{ machine, books }]: the books of the other machines that gave their picture, read only
  peers: { machines: [], down: {} }, // the other machines the last read named, and why one gave no picture
  kinds: {},            // by the name of every declared book of this machine, one that did not answer too: `company` or `personal`
}

const store = createStore(INITIAL, { name: 'deck-board' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

const isBook = (book) => !!book && typeof book.name === 'string' && Array.isArray(book.items)

/** The blocks of the other machines an answer carries: each with the books it gave, in the shape of a book of this machine. */
const machinesOf = (items) => (Array.isArray(items.machines) ? items.machines : [])
  .filter((block) => !!block && typeof block.machine === 'string' && Array.isArray(block.books))
  .map((block) => ({
    machine: block.machine,
    books: block.books.filter(isBook).map((book) => ({ ...book, links: book.links || [], health_advice: book.health_advice || {} })),
  }))

/** A read came back: the rows (the `items` answer) and the outlook, which is undefined when it could not be read. */
export function applyBoardRead({ items, outlook }) {
  takeAgentNames(items)
  store.setState((prev) => ({
    ...prev,
    loaded: true,
    today: typeof items.today === 'string' ? items.today : prev.today,
    books: (Array.isArray(items.books) ? items.books : []).filter(isBook).map((book) => ({
      ...book, links: book.links || [], health_advice: book.health_advice || {},
    })),
    outlook: outlook ?? null,
    outlookFailed: outlook === undefined,
    machines: machinesOf(items),
    peers: peersOf(items),
    kinds: kindsOf(items, prev.kinds),
    readFailure: null,
  }))
}

export function applyBoardFailure(code) {
  store.setState((prev) => ({ ...prev, readFailure: code }))
}

/** The operator put the children of one row in a new order: `reordered` is the backend's answer, the rows with their new places. */
export function applyReordered(book, reordered) {
  store.setState((prev) => ({
    ...prev,
    books: prev.books.map((entry) => (entry.name === book ? { ...entry, items: applyOrder(entry.items, reordered) } : entry)),
  }))
}

/** Forget everything (a test starts from the same place). */
export function resetBoard() {
  resetAgentNames()
  store.setState(INITIAL)
}
