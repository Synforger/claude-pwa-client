// The way of a row of "your turn" to its conversation. A row of the operator's has one door, `POST /deck/operator/items/{book}/{item}/conversation`:
// the backend opens the tab the operator is to talk with (the row's own tab; the tab of the tier that holds the row when its own is gone or
// there is none; a fork of its tab when that is at work, which it makes) and answers with that tab, and the screen moves to it. Anything else
// that goes to a tab (a card of a change or a proposal) has no row: a tab that sleeps is opened first (`POST /deck/operator/tabs/{tab}/open`).
// A failure (no tab holds the row, or it cannot be started) keeps the screen where it is and gives the sentence for the row. Used by the
// rows of the screen.

import { useCallback, useState } from 'react'
import { appendSession, getSnapshot as getSessionsSnapshot, selectTab } from '../../state/sessions.js'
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
 * @param {{ book: string, id: number } | null} [row] the row, for a row of the operator's: its way to a conversation is the row's door
 * @returns {{ go: (() => Promise<void>) | null, opening: boolean, error: Error | null }} `go` is null for a card with no tab to go to
 */
export function useGoToConversation(counterpart, row = null) {
  const [opening, setOpening] = useState(false)
  const [error, setError] = useState(null)
  const id = counterpart?.id
  const opens = counterpart ? needsOpening(counterpart) : false
  const book = row?.book
  const rowId = row?.id
  const viaRow = !!row

  const go = useCallback(async () => {
    setError(null)
    let target = id
    if (viaRow || opens) {
      setOpening(true)
      try {
        if (viaRow) {
          const opened = await postOpenRowConversation({ book, id: rowId })
          target = opened.tab
          // a fork made by this press is not in the screen's list yet
          if (opened.forked_session && !getSessionsSnapshot().sessions.some(s => s.id === target)) appendSession(opened.forked_session)
        } else {
          await postOpenTab(id)
        }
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
