// What the history GET told about each tab's record, held in memory for the chat's head lines and for reading back:
// where the record begins, where its conversations start, and what was unread when the tab was opened.
import { createStore } from '../../state/_store.js'

const store = createStore({ tabs: {} }, { name: 'history' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

function patch(sid, change) {
  store.setState(prev => ({ tabs: { ...prev.tabs, [sid]: { ...prev.tabs[sid], ...change } } }))
}

/** Takes what a history response says about the whole record (`oldest`, `rollovers`). */
export function noteRecord(sid, data) {
  patch(sid, { oldest: data.oldest ?? null, rollovers: data.rollovers || [] })
}

/** The tab was opened with the screen drawn up to `since` and its record ending at `until`. */
export function noteOpened(sid, since, until) {
  const unread = Number.isFinite(since) && Number.isFinite(until) && until > since ? { since, until } : null
  patch(sid, { unread })
}
