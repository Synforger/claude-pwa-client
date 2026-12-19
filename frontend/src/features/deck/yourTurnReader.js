// Reads "your turn" into the state: every book the first time, afterwards only the books whose revision changed since the
// picture was read. The screen calls it again whenever the revisions change.

import { fetchYourTurn } from './deckApi.js'
import { applyRead, applyReadFailure, getSnapshot } from './deckState.js'
import { booksToRead } from './yourTurnData.js'

/**
 * @param {{ signal?: AbortSignal, fetcher?: typeof fetchYourTurn, all?: boolean }} [options] `all` reads every book (and the other machines' rows) whatever the revisions say
 * @returns whether a read was made
 */
export async function readYourTurn({ signal, fetcher = fetchYourTurn, all = false } = {}) {
  const { loaded, revisions, readRevisions } = getSnapshot()
  const books = loaded && !all ? booksToRead(revisions, readRevisions) : null
  if (books !== null && books.length === 0) return false
  try {
    const response = await fetcher(books, signal)
    applyRead(books, revisions, response)
    return true
  } catch (error) {
    if (error?.name === 'AbortError') return false
    applyReadFailure(error?.code || 'unknown')
    return false
  }
}
