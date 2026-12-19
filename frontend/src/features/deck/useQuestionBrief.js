// The brief of the question the active conversation is about (`questionBrief.js`): the row a fork of Deck made before forks stopped holds (`deck_fork`), or the row the
// operator was sent to the active tab about (`questionTalk.js`, kept until the screen leaves the tab); null for any other conversation. The row is looked for in
// the rows "your turn" already holds, then read from the book (once for each row: the band is drawn from the first moment the screen is in the conversation).

import { useEffect, useState, useSyncExternalStore } from 'react'
import { getSnapshot as getSessionsSnapshot, subscribe as subscribeSessions } from '../../state/sessions.js'
import { fetchItems } from './deckApi.js'
import { getSnapshot as getDeckSnapshot } from './deckState.js'
import { clearQuestionTalk, getSnapshot as getTalk, subscribe as subscribeTalk } from './questionTalk.js'
import { briefOf, parseRowMark } from './questionBrief.js'

const read = new Map()

/** The mark of the row the active conversation is about: the fork's own, else the one the operator came about to this tab. */
function markOf() {
  const { sessions, activeId } = getSessionsSnapshot()
  const talk = getTalk()
  return sessions.find((session) => session.id === activeId)?.deck_fork ?? (talk && talk.tab === activeId ? talk.mark : null)
}

const subscribe = (listener) => {
  const stops = [subscribeSessions(listener), subscribeTalk(listener)]
  return () => stops.forEach((stop) => stop())
}

const activeIdOf = () => getSessionsSnapshot().activeId

function heldRow({ book, id }) {
  const { turn } = getDeckSnapshot()
  return [...turn.open, ...turn.answered].map((entry) => entry.item).find((item) => item.book === book && item.id === id) ?? null
}

/** @returns {{ title: string, question: string, conclusion: string, recommendation: string, candidates: string, due: string } | null} */
export function useQuestionBrief() {
  const mark = useSyncExternalStore(subscribe, markOf)
  const activeId = useSyncExternalStore(subscribeSessions, activeIdOf)
  const [brief, setBrief] = useState(null)
  // the screen left the tab the operator came to about a question: it is not about that question any more
  useEffect(() => {
    const talk = getTalk()
    if (talk && talk.tab !== activeId) clearQuestionTalk()
  }, [activeId])
  useEffect(() => {
    const row = parseRowMark(mark)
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
