// Fetches a tab's history from the backend and applies it to the screen (called by useChatStream and useReadingBack).
//
// The backend gives the latest window of messages, however long the screen stayed closed; what comes before it is
// read as the reader goes up (`before`). The screen lays the window over its own cache (the messages in memory and the
// copy saved in localStorage), matching by uuid. The backend says whether the window reached the line right after the
// screen's position (`since`) with `reached`; when it did not, the cache and the window would leave a hole between
// them, so the cache is dropped and the screen is rebuilt from the returned events alone.
//
// `after` is how far an earlier fetch on this screen got (transport's confirmed position): the backend
// then returns only the lines behind it, and the same `reached` rule holds.
import { apiFetch } from '../../_common/api.js'
import { LS_MESSAGES_V2_PREFIX } from '../../_common/constants.js'

/**
 * Path of the history request. `since` (the screen's offset for the tab), `after` (what an earlier fetch on this
 * screen took in) and `before` (the oldest position the screen holds, to read what comes before it) are left out when
 * unknown; 0 is a valid position.
 */
export function historyPath(sid, since, after, before) {
  const params = [['since', since], ['after', after], ['before', before]]
    .filter(([, pos]) => Number.isFinite(pos) && pos >= 0)
    .map(([name, pos]) => `${name}=${Math.floor(pos)}`)
  const base = `/jsonl/history/${encodeURIComponent(sid)}`
  return params.length > 0 ? `${base}?${params.join('&')}` : base
}

// Gives each event the position the response lists beside it, as the frames of the stream carry theirs.
function withPositions(data) {
  if (!Array.isArray(data.positions)) return data
  return { ...data, events: data.events.map((event, i) => ({ ...event, pos: data.positions[i] })) }
}

/**
 * Fetches the history as `{ events, pos, reached, oldest, rollovers }`, each event with its `pos`; null when it could
 * not be fetched (the stream replay fills in).
 */
export async function fetchHistory(sid, since, after, before) {
  try {
    const response = await apiFetch(historyPath(sid, since, after, before))
    if (!response || !response.ok) return null
    const data = await response.json().catch(() => null)
    return data && Array.isArray(data.events) ? withPositions(data) : null
  } catch {
    return null
  }
}

/** Removes the copy of the tab's messages saved in localStorage. */
export function removeSavedMessages(sid) {
  try { localStorage.removeItem(LS_MESSAGES_V2_PREFIX + sid) } catch { /* storage unavailable */ }
}

/**
 * Applies fetched history to the screen; returns whether the cache was dropped.
 *
 * - `reached === false`: dropCache(sid) runs before any event is applied, so the screen is rebuilt
 *   from the returned events alone. A response without `reached` (an older backend) cannot say
 *   whether anything is missing, so the cache is kept.
 * - dropWhenNotReached false: the cache is kept (the caller already dropped it).
 * - Events go to ingest(event) one by one; applying stops once isCancelled() is true.
 */
export function ingestHistory(data, { sid, dropCache, ingest, isCancelled = () => false, dropWhenNotReached = true }) {
  const shouldDrop = dropWhenNotReached && data.reached === false
  if (shouldDrop) dropCache(sid)
  for (const event of data.events) {
    if (isCancelled()) break
    ingest(event)
  }
  return shouldDrop
}
