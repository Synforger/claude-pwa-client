// The copy of Deck the screen keeps (the truth is the notebook files behind the backend): the count and revisions the
// `deck` channel carries, and the picture of "your turn" read through the operator's doors. The steps that change the
// picture are in yourTurnData.js; this file holds the store and sets it.

import { createStore } from '../../state/_store.js'
import { takeBundle, takeEntry } from './proposalData.js'
import { resetAgentNames, takeAgentNames } from './agentNames.js'
import { EMPTY_TURN, kindsOf, mergeRead, moveToAnswered, peersOf, takeDone, takeNews } from './yourTurnData.js'

const INITIAL = {
  count: null,          // how many rows wait for the operator (from the channel; null until its first picture)
  revisions: {},        // by book, a number that changes whenever a write went through the backend
  loaded: false,        // the first read of "your turn" has come back
  readRevisions: {},    // the revisions the picture was read at
  turn: EMPTY_TURN,
  peers: { machines: [], down: {} }, // the other machines the last read named, and why one gave no picture
  kinds: {},            // by the name of each book of this machine: `company` for a book inside a boundary, `personal` for one with none (the split of the screens reads it)
  changes: [],          // the lines of the record the operator has not looked at (changes a tab already wrote), as `GET /deck/operator/changes` gives them
  readFailure: null,    // the code of the failure of the last read, null after one that went through
}

const store = createStore(INITIAL, { name: 'deck' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

const isCount = (value) => Number.isInteger(value) && value >= 0
const isRevisions = (value) => !!value && typeof value === 'object' && !Array.isArray(value)
  && Object.values(value).every((number) => typeof number === 'number')

/** Take in a picture of the `deck` channel. A malformed one leaves what is there (an old screen against a newer backend must not fall). */
export function applyDeckFrame(data) {
  if (!data || typeof data !== 'object' || !isCount(data.your_turn) || !isRevisions(data.revisions)) return
  store.setState((prev) => ({ ...prev, count: data.your_turn, revisions: data.revisions }))
}

/** A read of the books named (null = all) came back, asked for when the books stood at `revisions`. */
export function applyRead(books, revisions, response) {
  takeAgentNames(response)
  store.setState((prev) => ({
    ...prev,
    loaded: true,
    readFailure: null,
    readRevisions: books === null ? revisions : { ...prev.readRevisions, ...Object.fromEntries(books.map((book) => [book, revisions[book]])) },
    turn: mergeRead(prev.turn, books, response),
    peers: peersOf(response),
    kinds: kindsOf(response, prev.kinds),
  }))
}

export function applyReadFailure(code) {
  store.setState((prev) => ({ ...prev, readFailure: code }))
}

/** The operator answered `item`: its row moves to "answered" now, and the count of the band goes down with it. */
export function applyAnswered(item) {
  store.setState((prev) => {
    const turn = moveToAnswered(prev.turn, item)
    if (turn === prev.turn) return prev
    return { ...prev, turn, count: prev.count === null ? null : Math.max(0, prev.count - 1) }
  })
}

/** The operator did the do `item` (pressed "did it"): its row leaves "your turn" now, and the count of the band goes down with it. */
export function applyDone(item) {
  store.setState((prev) => {
    const turn = takeDone(prev.turn, item)
    if (turn === prev.turn) return prev
    return { ...prev, turn, count: prev.count === null ? null : Math.max(0, prev.count - 1) }
  })
}

/** The operator saw the news `lines` (`{book, eventId}`): they leave "your turn" now, and the count goes down with them. */
export function applyNewsSeen(lines) {
  store.setState((prev) => {
    const turn = takeNews(prev.turn, lines)
    const gone = prev.turn.news.length - turn.news.length
    return gone === 0 ? prev : { ...prev, turn, count: prev.count === null ? null : Math.max(0, prev.count - gone) }
  })
}

/** The operator decided the whole bundle `key` of the proposals. */
export function applyBundleDecided(key) {
  store.setState((prev) => ({ ...prev, turn: takeBundle(prev.turn, key) }))
}

/** The operator decided one entry (`entryKey`, see proposalData.js) of the bundle `key`. */
export function applyEntryDecided(key, entryKey) {
  store.setState((prev) => ({ ...prev, turn: takeEntry(prev.turn, key, entryKey) }))
}

/** A read of the changes came back: they are the whole column (a malformed picture leaves what is there). */
export function applyChangesRead(response) {
  if (!response || !Array.isArray(response.changes)) return
  store.setState((prev) => ({ ...prev, changes: response.changes }))
}

/** The operator looked at (or put back) the lines `lines` (`{book, eventId}`: an id is the book's own): they leave the column at once. */
export function applyChangesSeen(lines) {
  const gone = new Set(lines.map(({ book, eventId }) => `${book}:${eventId}`))
  store.setState((prev) => ({ ...prev, changes: prev.changes.filter((line) => !gone.has(`${line.book}:${line.event_id}`)) }))
}

/** Forget everything (a test starts from the same place). */
export function resetDeck() {
  resetAgentNames()
  store.setState(INITIAL)
}
