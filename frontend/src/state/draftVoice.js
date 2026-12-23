// The mark "filled by voice" of the drafts: the tabs whose draft holds words put in by the input-only listening. A send
// of such a draft says `voice: 'input'`, so the agent reads it as spoken words. The mark stays through hand edits and
// goes down when the draft is emptied or sent. It is saved with the drafts (`features/chat/useChatStorage.js`), so it
// lasts as long as they do.

import { createStore } from './_store.js'

const LS_KEY = 'cpc_v1_input_voice'   // the ids of the marked tabs

function initial() {
  try {
    const saved = JSON.parse(localStorage.getItem(LS_KEY))
    if (Array.isArray(saved)) return Object.fromEntries(saved.map((sid) => [sid, true]))
  } catch { /* nothing saved, or no localStorage */ }
  return {}
}

const store = createStore(initial(), { name: 'draftVoice' })

export const isDraftVoice = (sid) => !!store.getSnapshot()[sid]

export function markDraftVoice(sid) {
  if (!sid) return
  store.setState((prev) => (prev[sid] ? prev : { ...prev, [sid]: true }))
}

export function unmarkDraftVoice(sid) {
  store.setState((prev) => {
    if (!prev[sid]) return prev
    const next = { ...prev }
    delete next[sid]
    return next
  })
}

/** Write the marks of the drafts being saved (`drafts`: tab id -> text). A tab whose draft is empty has no mark. */
export function saveDraftVoice(drafts) {
  const marked = Object.keys(store.getSnapshot()).filter((sid) => drafts[sid])
  try { localStorage.setItem(LS_KEY, JSON.stringify(marked)) } catch { /* ignore */ }
}
