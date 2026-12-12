// Reads the rows and the outlook into the board's state, and asks the backend to put a row in a new place. The screens call
// `readBoard` again whenever a revision of the deck channel changes.

import { fetchItems, fetchOutlook, postReorder } from './deckApi.js'
import { applyBoardFailure, applyBoardRead, applyReordered } from './boardState.js'

/**
 * Read every book's rows and the outlook. The rows are what the screens need: when they cannot be read the failure is kept and the
 * picture stays; when only the outlook cannot, the rows are shown and the outlook says it could not be read.
 * @param {{ signal?: AbortSignal, itemsFetcher?: typeof fetchItems, outlookFetcher?: typeof fetchOutlook }} [options]
 * @returns whether a read was made
 */
export async function readBoard({ signal, itemsFetcher = fetchItems, outlookFetcher = fetchOutlook } = {}) {
  const [items, outlook] = await Promise.allSettled([itemsFetcher(null, signal), outlookFetcher(signal)])
  if (items.status === 'rejected') {
    if (items.reason?.name === 'AbortError') return false
    applyBoardFailure(items.reason?.code || 'unknown')
    return false
  }
  if (outlook.status === 'rejected' && outlook.reason?.name === 'AbortError') return false
  applyBoardRead({ items: items.value, outlook: outlook.status === 'fulfilled' ? outlook.value : undefined })
  return true
}

/**
 * Put the children of `parentId` in the order `ids`. The picture takes the new places at once from the answer.
 * @returns {Promise<string | null>} null when it went through, else the code of the refusal (the caller reads again)
 */
export async function reorderRows({ book, parentId, ids, reorderer = postReorder }) {
  try {
    const answer = await reorderer({ book, parentId, ids })
    applyReordered(book, answer.items)
    return null
  } catch (error) {
    return error?.code || 'unknown'
  }
}
