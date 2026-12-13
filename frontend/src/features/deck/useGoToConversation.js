// The way of a row of "your turn" to its conversation: a tab that is open and awake is moved to at once; a tab that sleeps is opened by the
// backend first (`POST /deck/operator/tabs/{tab}/open`), and the screen moves when that is done. A row whose tab is gone from the list or
// that has none goes through the row (`POST /deck/operator/items/{book}/{item}/conversation`), which opens the tab of the tier that holds
// the row and answers with that tab. A failure (no tab holds the row, or it cannot be started) keeps the screen where it is and gives the
// sentence for the row. Used by the rows of the screen.

import { useCallback, useState } from 'react'
import { selectTab } from '../../state/sessions.js'
import { setOverlay } from '../../state/ui.js'
import { DeckApiError, postOpenRowConversation, postOpenTab } from './deckApi.js'
import { needsOpening } from './yourTurnRow.js'

/** Move to the conversation of a tab and leave the Deck screen (the answer is given there, in the usual talk screen). */
export function moveToConversation(sid) {
  selectTab(sid)
  setOverlay('deck', false)
}

/**
 * @param {{ id: string, kind: string, asleep: boolean } | null} counterpart the tab of the row (see `counterpartOf`)
 * @param {{ book: string, id: number } | null} [row] the row, for a row of the operator's: it has a way to a conversation when its tab is gone or it has none
 * @returns {{ go: (() => Promise<void>) | null, opening: boolean, error: Error | null }} `go` is null for a row with no conversation to go to
 */
export function useGoToConversation(counterpart, row = null) {
  const [opening, setOpening] = useState(false)
  const [error, setError] = useState(null)
  const id = counterpart?.id
  const opens = counterpart ? needsOpening(counterpart) : false
  const viaRow = !!row && (!counterpart || counterpart.kind === 'gone')
  const book = row?.book
  const rowId = row?.id

  const go = useCallback(async () => {
    setError(null)
    let target = id
    if (viaRow || opens) {
      setOpening(true)
      try {
        target = viaRow ? (await postOpenRowConversation({ book, id: rowId })).tab : (await postOpenTab(id), id)
      } catch (caught) {
        setError(caught instanceof DeckApiError ? caught : new DeckApiError('network', '', 0))
        setOpening(false)
        return
      }
      setOpening(false)
    }
    moveToConversation(target)
  }, [id, opens, viaRow, book, rowId])

  return { go: id || viaRow ? go : null, opening, error }
}
