// The events of the calendars of the open tab: read when the week opens, when the tab changes and on `reload`, held by the component
// only (never in a store of the screen or in the browser's storage).

import { useCallback, useEffect, useState } from 'react'
import { fetchCalendar } from './deckApi.js'

const NOTHING_READ = { events: [], unreadCount: 0 }
const NOT_CONNECTED = 'calendar_not_configured'
// The backend does not know the tab the screen has open: `session_not_found` from the reading of `/calendar/events`, `deck_unknown_tab` from Deck's own check.
const UNKNOWN_TAB_CODES = new Set(['deck_unknown_tab', 'session_not_found'])

/** → `{ status, events, unreadCount, reload }`; status is 'no_tab' without an open tab, 'loading' until the tab's first answer,
    then 'ready', 'unconnected' (the tab's tier has no calendar), 'unknown_tab' (the backend does not know the tab) or 'unreadable'. */
export function useWeekEvents(sessionId, range) {
  const [turn, setTurn] = useState(0)
  const [answer, setAnswer] = useState(null)

  useEffect(() => {
    if (!sessionId) return undefined
    const abort = new AbortController()
    const take = (status, read = NOTHING_READ) => {
      if (!abort.signal.aborted) setAnswer({ sessionId, turn, status, ...read })
    }
    fetchCalendar(sessionId, range, abort.signal).then(
      (body) => take('ready', { events: body.events, unreadCount: body.unread_calendars }),
      (error) => take(error?.code === NOT_CONNECTED ? 'unconnected' : UNKNOWN_TAB_CODES.has(error?.code) ? 'unknown_tab' : 'unreadable'),
    )
    return () => abort.abort()
  }, [sessionId, range, turn])

  const reload = useCallback(() => setTurn((was) => was + 1), [])
  // Another tab's answer is never shown: its tier may have another calendar.
  const shown = answer?.sessionId === sessionId ? answer : null
  return {
    status: !sessionId ? 'no_tab' : shown?.status ?? 'loading',
    events: shown?.events ?? NOTHING_READ.events,
    unreadCount: shown?.unreadCount ?? NOTHING_READ.unreadCount,
    reload,
  }
}
