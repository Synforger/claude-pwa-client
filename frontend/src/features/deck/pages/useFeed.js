// A list of a page or a sheet read from the backend's door (`pageApi.js`), and read again each time the board is, so what a tab writes shows. Until the door has answered, or when it does not
// (an older backend), the list is none: `{ entries, isBacked }`. `read` must be the same function between renders (a `useCallback`) or the list is read again every time. Used by `PageTimeline.jsx`,
// `PageQuestions.jsx` and `SheetQuestions.jsx`.

import { useEffect, useState, useSyncExternalStore } from 'react'
import { getSnapshot, subscribe } from '../boardState.js'

const NONE = []

/**
 * @template Entry
 * @param {{ page: import('./pageState.js').Page, read: (row: { book: string, id: number }, signal: AbortSignal) => Promise<Entry[]>, }} feed
 * @returns {{ entries: Entry[], isBacked: boolean }}
 */
export function useFeed({ page, read }) {
  const { books } = useSyncExternalStore(subscribe, getSnapshot)
  const key = `${page.kind}:${page.book}:${page.id}`
  const [got, setGot] = useState({ key: null, entries: null })
  useEffect(() => {
    if (page.kind === 'book') return undefined
    const controller = new AbortController()
    read({ book: page.book, id: page.id }, controller.signal)
      .then((entries) => setGot({ key, entries }))
      .catch((error) => { if (error?.name !== 'AbortError') setGot({ key, entries: null }) })
    return () => controller.abort()
  }, [key, books, read, page.kind, page.book, page.id])
  if (got.key === key && got.entries) return { entries: got.entries, isBacked: true }
  return { entries: NONE, isBacked: false }
}
