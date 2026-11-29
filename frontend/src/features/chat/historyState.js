// What the history GET told about each tab's record, held in memory for reading back: where the record begins.
import { createStore } from '../../state/_store.js'

const store = createStore({ tabs: {} }, { name: 'history' })

export const getSnapshot = () => store.getSnapshot()

function patch(sid, change) {
  store.setState(prev => ({ tabs: { ...prev.tabs, [sid]: { ...prev.tabs[sid], ...change } } }))
}

/** Takes what a history response says about the whole record (`oldest`). */
export function noteRecord(sid, data) {
  patch(sid, { oldest: data.oldest ?? null })
}
