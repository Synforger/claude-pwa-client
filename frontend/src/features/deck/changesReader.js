// Reads the changes the operator has not looked at into the state: every book, each time the screen asks (a change of the revisions asks).

import { fetchChanges } from './deckApi.js'
import { applyChangesRead } from './deckState.js'

/**
 * @param {{ signal?: AbortSignal, fetcher?: typeof fetchChanges }} [options]
 * @returns whether a read was made; a read that failed leaves what is there (the column is a second thing the screen asks, and the questions do not wait for it)
 */
export async function readChanges({ signal, fetcher = fetchChanges } = {}) {
  try {
    applyChangesRead(await fetcher(signal))
    return true
  } catch {
    return false
  }
}
