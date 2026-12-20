// The events of the calendars of every book: read when the week opens and on `reload`, held by the component only (never in a store of the screen
// or in the browser's storage). The screen reads all the books whichever tab is open; a book that cannot be read leaves the others be.

import { useCallback, useEffect, useState } from 'react'
import { fetchCalendar } from './deckApi.js'

const NOTHING_READ = { events: [], unreadCount: 0, books: [], unreachable: [] }
const NOT_CONNECTED = 'calendar_not_configured'
// A book's calendar cannot be read: the only failure the week shows in red. Every other code is a grey line that names the code.
const UNREACHABLE = 'calendar_unreachable'
// A failure that came without a code is one of the network's (the request never got an answer).
const NO_CODE = 'network'

/** What an answer says: 'unconnected' when no book has a calendar, 'unreadable' when a book's calendar cannot be reached (the events of the others
    are still drawn), else 'ready'. */
function readOf(body) {
  const books = body.books.map((line) => line.book)
  const unreachable = body.books.filter((line) => line.error === UNREACHABLE).map((line) => line.book)
  const unconnected = body.books.every((line) => line.error === NOT_CONNECTED)
  const status = unconnected ? 'unconnected' : unreachable.length > 0 ? 'unreadable' : 'ready'
  return { status, read: { events: body.events, unreadCount: body.unread_calendars, books, unreachable } }
}

/** → `{ status, code, events, unreadCount, books, unreachable, reload }`; status is 'loading' until the first answer, then 'ready', 'unconnected' (no book
    has a calendar), 'unreadable' (a book's calendar cannot be reached: `unreachable` names the books, the events of the others are drawn) or 'failed'
    (the read itself failed). `code` is the code a failure came with (null when nothing failed); `books` are the books that were read. */
export function useWeekEvents(range) {
  const [turn, setTurn] = useState(0)
  const [answer, setAnswer] = useState(null)

  useEffect(() => {
    const abort = new AbortController()
    fetchCalendar(range, abort.signal).then(
      (body) => {
        if (!abort.signal.aborted) setAnswer({ code: null, ...readOf(body) })
      },
      (error) => {
        if (!abort.signal.aborted) setAnswer({ status: 'failed', code: error?.code || NO_CODE, read: NOTHING_READ })
      },
    )
    return () => abort.abort()
  }, [range, turn])

  const reload = useCallback(() => setTurn((was) => was + 1), [])
  return { status: answer?.status ?? 'loading', code: answer?.code ?? null, ...(answer?.read ?? NOTHING_READ), reload }
}
