// A list of a page or a sheet read from the backend's door (`pageApi.js`), and read again each time the board is, so what a tab writes shows. Until the door has answered, or when it does not
// (the questions table's door is not in every backend), the list is what `fromRows` makes of the rows (`pageFeed.js`), none when it is not given: `{ entries, isBacked }`. Used by `PageTimeline.jsx`,
// `PageQuestions.jsx` and `SheetQuestions.jsx`.

import { useEffect, useState, useSyncExternalStore } from 'react'
import { getSnapshot, subscribe } from '../boardState.js'

/**
 * @template Entry
 * @param {{ page: import('./pageState.js').Page, read: (row: { book: string, id: number }, signal: AbortSignal) => Promise<Entry[]>, fromRows?: (page: import('./pageState.js').Page, book: object) => Entry[] }} feed
 * @returns {{ entries: Entry[], isBacked: boolean }}
 */
export function useFeed({ page, read, fromRows = null }) {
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
  return { entries: book && fromRows ? fromRows(page, book) : [], isBacked: false }
}
