// Takes the `deck` channel of the unified stream into the state (the band's count and the revisions of the books). Put once on a
// screen that always stands (the top bar's Deck button), so the count is there before the screen is opened.

import { useEffect } from 'react'
import { deckSse } from '../../transport/select.ts'
import { applyDeckFrame } from './deckState.js'

export function useDeckChannel() {
  useEffect(() => deckSse.subscribe(applyDeckFrame), [])
}
