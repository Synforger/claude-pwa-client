// The sentences the input-only listening wrote out, waiting for the input field to add them to the draft of their tab
// (`features/chat/useSpokenText.js`). Kept in the order they came until the field takes them: a conversion of the
// keyboard that is open in the field keeps them here until it closes.

import { createStore } from './_store.js'

const store = createStore({}, { name: 'spokenText' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Keep `text` for the draft of the tab `sid` (an empty text keeps nothing). */
export function appendSpoken(sid, text) {
  if (!sid || !text) return
  store.setState((prev) => ({ ...prev, [sid]: [...(prev[sid] || []), text] }))
}

/** The sentences kept for the tab `sid` (empty for none), which are no longer kept after this. */
export function takeSpoken(sid) {
  const said = getSnapshot()[sid] || []
  if (said.length) store.setState((prev) => { const next = { ...prev }; delete next[sid]; return next })
  return said
}
