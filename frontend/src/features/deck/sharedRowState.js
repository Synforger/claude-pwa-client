// What a row of "your turn" holds while the operator decides on it (the press on its way, the failure, the sentence in its line), kept once for all the places the row stands in: a proposal or a card of changes that
// stands under two headings is one, so a press holds every place of it, and a refusal is told in every place. Held in memory only, and forgotten when the last place leaves the screen. Used by ProposalCard.jsx and ChangedCard.jsx.

import { useCallback, useEffect, useSyncExternalStore } from 'react'
import { createStore } from '../../state/_store.js'

const store = createStore({ states: new Map() }, { name: 'deck-shared-row-state' })
// how many places of a row are on the screen now
const shownAt = new Map()

const put = (key, state) => store.setState(({ states }) => {
  const next = new Map(states)
  if (state) next.set(key, state)
  else next.delete(key)
  return { states: next }
})

/**
 * @param {string} key names the row across its places
 * @param {object} initial what the row holds before anything is done to it (a constant)
 * @returns {[object, (values: object) => void]} the state, and the way to put values in it
 */
export function useSharedRowState(key, initial) {
  const { states } = useSyncExternalStore(store.subscribe, store.getSnapshot)
  useEffect(() => {
    shownAt.set(key, (shownAt.get(key) ?? 0) + 1)
    return () => {
      shownAt.set(key, shownAt.get(key) - 1)
      // the places of a row are drawn anew when a heading moves them: the state is forgotten only when none is back after the drawing
      queueMicrotask(() => {
        if (shownAt.get(key)) return
        shownAt.delete(key)
        put(key, null)
      })
    }
  }, [key])
  // a write that comes back after the last place left has no one to tell
  const patch = useCallback((values) => {
    if (shownAt.get(key)) put(key, { ...initial, ...store.getSnapshot().states.get(key), ...values })
  }, [key, initial])
  return [states.get(key) ?? initial, patch]
}
