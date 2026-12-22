// The writes of the operator that are on their way, by row: a row that stands in two places is one row, so a press that writes it (an answer, "did it") holds every place of it until the write is back, and a refusal is told in every place.
// Held in memory only. Used by YourTurnRow.jsx and DoRow.jsx.

import { useEffect, useSyncExternalStore } from 'react'
import { createStore } from '../../state/_store.js'
import { rowKey } from './boardData.js'

const NO_WRITE = Object.freeze({ busy: false, error: null })

// how many places of a row are on the screen now, so a refusal that is told in all of them is forgotten when the last one leaves
const shownAt = new Map()

const store = createStore({ writes: new Map() }, { name: 'deck-row-writes' })

const setWrite = (key, write) => store.setState(({ writes }) => {
  const next = new Map(writes)
  if (write) next.set(key, write)
  else next.delete(key)
  return { writes: next }
})

/** Run `write` for the row `item` (`{ book, id }`) unless one is on its way already; a failure is kept for the row until its next write starts. */
export async function runRowWrite(item, write) {
  const key = rowKey(item)
  if (store.getSnapshot().writes.get(key)?.busy) return
  setWrite(key, { busy: true, error: null })
  try {
    await write()
    setWrite(key, null)
  } catch (error) {
    setWrite(key, { busy: false, error })
  }
}

/** → `{ busy, error }`: whether a write of the row `item` is on its way, and the failure of the last one (the same in every place the row stands in). */
export function useRowWrite(item) {
  const { writes } = useSyncExternalStore(store.subscribe, store.getSnapshot)
  const key = rowKey(item)
  useEffect(() => {
    shownAt.set(key, (shownAt.get(key) ?? 0) + 1)
    return () => {
      const left = shownAt.get(key) - 1
      if (left > 0) shownAt.set(key, left)
      else {
        shownAt.delete(key)
        const write = store.getSnapshot().writes.get(key)
        if (write && !write.busy) setWrite(key, null)
      }
    }
  }, [key])
  return writes.get(key) ?? NO_WRITE
}

/** Forget every write (a test starts from the same place). */
export function resetRowWrites() {
  shownAt.clear()
  store.setState({ writes: new Map() })
}
