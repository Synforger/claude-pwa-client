// The way of a row of "your turn" to its conversation: a tab that is open and awake is moved to at once; a tab that sleeps or is gone from
// the list is opened by the backend first (`POST /deck/operator/tabs/{tab}/open`), and the screen moves when that is done. A failure (the tab
// is gone for good, or cannot be started) keeps the screen where it is and gives the sentence for the row. Used by the rows of the screen.

import { useCallback, useState } from 'react'
import { selectTab } from '../../state/sessions.js'
import { setOverlay } from '../../state/ui.js'
import { DeckApiError, postOpenTab } from './deckApi.js'
import { needsOpening } from './yourTurnRow.js'

/** Move to the conversation of a tab and leave the Deck screen (the answer is given there, in the usual talk screen). */
export function moveToConversation(sid) {
  selectTab(sid)
  setOverlay('deck', false)
}

/**
 * @param {{ id: string, kind: string, asleep: boolean } | null} counterpart the tab of the row (see `counterpartOf`)
 * @returns {{ go: (() => Promise<void>) | null, opening: boolean, error: Error | null }} `go` is null for a row with no tab to go to
 */
export function useGoToConversation(counterpart) {
  const [opening, setOpening] = useState(false)
  const [error, setError] = useState(null)
  const id = counterpart?.id
  const opens = counterpart ? needsOpening(counterpart) : false

  const go = useCallback(async () => {
    if (!id) return
    setError(null)
    if (opens) {
      setOpening(true)
      try {
        await postOpenTab(id)
      } catch (caught) {
        setError(caught instanceof DeckApiError ? caught : new DeckApiError('network', '', 0))
        setOpening(false)
        return
      }
      setOpening(false)
    }
    moveToConversation(id)
  }, [id, opens])

  return { go: id ? go : null, opening, error }
}
