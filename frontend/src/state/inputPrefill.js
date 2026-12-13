// The sentence Deck writes in the input field of a conversation the operator is sent to ("to the conversation" of a proposal, of a change, of an answered
// row), so that the talk starts with what it is about. It is only written: the operator sends it, and a field that already holds what the operator was
// typing keeps it. One sentence for each tab, kept until the field of that tab takes it (`takePrefill`, in `features/chat/ChatInput.jsx`).

import { createStore } from './_store.js'

const store = createStore({}, { name: 'inputPrefill' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** Keep `text` for the input field of the tab `sid` (an empty text keeps nothing). */
export function setPrefill(sid, text) {
  if (!sid || !text) return
  store.setState((prev) => ({ ...prev, [sid]: text }))
}

/** The sentence kept for the tab `sid` ('' for none), which is no longer kept after this. */
export function takePrefill(sid) {
  const text = sid ? getSnapshot()[sid] || '' : ''
  if (text) store.setState((prev) => { const next = { ...prev }; delete next[sid]; return next })
  return text
}
