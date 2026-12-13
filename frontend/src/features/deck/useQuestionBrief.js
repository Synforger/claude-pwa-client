// The brief of the question the active conversation is the fork of (`questionBrief.js`), or null when the conversation is no fork of Deck. The row is looked
// for in the rows "your turn" already holds, then read from the book (once for each row: the band is drawn from the first moment the screen is in the fork).

import { useEffect, useState, useSyncExternalStore } from 'react'
import { getSnapshot as getSessionsSnapshot, subscribe as subscribeSessions } from '../../state/sessions.js'
import { fetchItems } from './deckApi.js'
import { getSnapshot as getDeckSnapshot } from './deckState.js'
import { briefOf, parseForkMark } from './questionBrief.js'

const read = new Map()

const markOf = () => getSessionsSnapshot().sessions.find((session) => session.id === getSessionsSnapshot().activeId)?.deck_fork ?? null

function heldRow({ book, id }) {
  const { turn } = getDeckSnapshot()
  return [...turn.open, ...turn.answered].map((entry) => entry.item).find((item) => item.book === book && item.id === id) ?? null
}

/** @returns {{ title: string, conclusion: string, recommendation: string, candidates: string, due: string } | null} */
export function useQuestionBrief() {
  const mark = useSyncExternalStore(subscribeSessions, markOf)
  const [brief, setBrief] = useState(null)
  useEffect(() => {
    const row = parseForkMark(mark)
    if (!row) { setBrief(null); return undefined }
    const key = `${row.book}:${row.id}`
    const held = heldRow(row)
    if (held) read.set(key, briefOf(held))
    if (read.has(key)) { setBrief(read.get(key)); return undefined }
    setBrief(null)
    const controller = new AbortController()
    fetchItems([row.book], controller.signal)
      .then(({ books }) => {
        const item = books.find((book) => book.name === row.book)?.items.find((candidate) => candidate.id === row.id)
        if (!item) return
        read.set(key, briefOf(item))
        setBrief(read.get(key))
      })
      .catch(() => { /* the band is only a help: with no row it is not drawn */ })
    return () => controller.abort()
  }, [mark])
  return brief
}
