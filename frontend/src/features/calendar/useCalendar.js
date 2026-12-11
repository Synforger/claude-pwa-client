// The events of the calendar of the open tab: read when the ticket list opens, when the tab changes and on `reload`,
// held by the component only (never in a store of the screen or in the browser's storage).

import { useCallback, useEffect, useState } from 'react'
import { fetchCalendarEvents } from './calendarApi.js'
import { rangeFrom } from './calendarView.js'

const NOTHING_READ = { events: [], unreadCount: 0 }

/** → `{ status, events, unreadCount, range, busy, reload }`; status is 'loading' until the tab's first answer, then
    'ready', 'unconnected' (the tab's tier has no calendar) or 'unreadable'. */
export function useCalendar(sessionId) {
  const [turn, setTurn] = useState(0)
  const [answer, setAnswer] = useState(null)

  useEffect(() => {
    if (!sessionId) return undefined
    const abort = new AbortController()
    const range = rangeFrom(new Date())
    const take = (status, read = NOTHING_READ) => {
      if (!abort.signal.aborted) setAnswer({ sessionId, turn, status, ...read, range })
    }
    fetchCalendarEvents(sessionId, range, abort.signal).then(
      (read) => (read ? take('ready', read) : take('unconnected')),
      () => take('unreadable'),
    )
    return () => abort.abort()
  }, [sessionId, turn])

  const reload = useCallback(() => setTurn((was) => was + 1), [])
  // Another tab's answer is never shown: its tier may have another calendar.
  const shown = answer?.sessionId === sessionId ? answer : null
  return {
    status: shown?.status ?? 'loading',
    events: shown?.events ?? NOTHING_READ.events,
    unreadCount: shown?.unreadCount ?? NOTHING_READ.unreadCount,
    range: shown?.range ?? null,
    busy: shown?.turn !== turn,
    reload,
  }
}
