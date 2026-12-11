// The one request of the calendar: `GET /calendar/events`. What it answers is drawn and kept nowhere.

import { apiFetch } from '../../_common/api.js'

// The backend asks Google for every calendar, so it gets longer than the usual request.
const TIMEOUT_MS = 20_000
const NOT_CONNECTED = 'calendar_not_configured'

/** → `{ events, unreadCount }`: the events between two times of the calendar the tab `sessionId` has, and how many of
    its calendars could not be read. null when its tier has none connected; throws when nothing can be read. */
export async function fetchCalendarEvents(sessionId, { start, end }, signal) {
  const query = new URLSearchParams({ session: sessionId, from: start.toISOString(), to: end.toISOString() })
  const response = await apiFetch(`/calendar/events?${query}`, { signal, timeoutMs: TIMEOUT_MS, retry: 0, cache: 'no-store' })
  const body = await response.json().catch(() => null)
  if (response.ok) return { events: body.events, unreadCount: body.unread_calendars }
  if (body?.detail?.code === NOT_CONNECTED) return null
  throw new Error(`calendar: HTTP ${response.status}`)
}
