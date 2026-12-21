// A list of a page read from the backend's door when it answers, else from what the rows say of themselves (`pageFeed.js`): `{ entries, isBacked }`. It is read again each time the board is, so what a tab
// writes shows on the page. The one place that chooses between the door and the rows, for the timeline and the questions alike. Used by `PageTimeline.jsx` and `PageQuestions.jsx`.

import { useEffect, useState, useSyncExternalStore } from 'react'
import { getSnapshot, subscribe } from '../boardState.js'

/**
 * @template Entry
 * @param {{ page: import('./pageState.js').Page, read: (row: { book: string, id: number }, signal: AbortSignal) => Promise<Entry[]>, fromRows: (page: import('./pageState.js').Page, book: object) => Entry[] }} feed
 * @returns {{ entries: Entry[], isBacked: boolean }}
 */
export function useFeed({ page, read, fromRows }) {
  const { books } = useSyncExternalStore(subscribe, getSnapshot)
  const book = books.find((entry) => entry.name === page.book)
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
  return { entries: book ? fromRows(page, book) : [], isBacked: false }
}
