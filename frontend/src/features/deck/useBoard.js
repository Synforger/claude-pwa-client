// The rows for a screen: reads them when the screen opens and again whenever a revision of a book changes.

import { useCallback, useEffect, useState, useSyncExternalStore } from 'react'
import { getSnapshot as getBoardSnapshot, subscribe as subscribeBoard } from './boardState.js'
import { getSnapshot as getDeckSnapshot, subscribe as subscribeDeck } from './deckState.js'
import { readBoard } from './boardReader.js'
import { usePeerPoll } from './usePeerPoll.js'

export function useBoard() {
  const board = useSyncExternalStore(subscribeBoard, getBoardSnapshot)
  const { revisions } = useSyncExternalStore(subscribeDeck, getDeckSnapshot)
  const [retry, setRetry] = useState(0)
  // A change of the numbers is the only thing that asks for a read: a new object each frame would read in a loop.
  const revisionKey = JSON.stringify(revisions)
  useEffect(() => {
    const controller = new AbortController()
    readBoard({ signal: controller.signal })
    return () => controller.abort()
  }, [revisionKey, retry])
  const reload = useCallback(() => setRetry((count) => count + 1), [])
  const read = useCallback(() => { readBoard({}) }, [])
  usePeerPoll(board.peers.machines.length > 0, read)
  return { ...board, reload }
}
