// The picture of "your turn" (and the changes the tabs wrote) for the screen: reads it when the screen opens and again whenever a book's revision changes.

import { useCallback, useEffect, useState, useSyncExternalStore } from 'react'
import { getSnapshot, subscribe } from './deckState.js'
import { readChanges } from './changesReader.js'
import { usePeerPoll } from './usePeerPoll.js'
import { readYourTurn } from './yourTurnReader.js'

export function useYourTurn() {
  const snapshot = useSyncExternalStore(subscribe, getSnapshot)
  const [retry, setRetry] = useState(0)
  // A change of the numbers is the only thing that asks for a read: a new object each frame would read in a loop.
  const revisionKey = JSON.stringify(snapshot.revisions)
  useEffect(() => {
    const controller = new AbortController()
    readYourTurn({ signal: controller.signal })
    readChanges({ signal: controller.signal })
    return () => controller.abort()
  }, [revisionKey, retry])
  const reload = useCallback(() => setRetry((count) => count + 1), [])
  const readAll = useCallback(() => { readYourTurn({ all: true }) }, [])
  usePeerPoll(snapshot.peers.machines.length > 0, readAll)
  return { ...snapshot, reload }
}
