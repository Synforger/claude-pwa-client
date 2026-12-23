// Which way of using the microphone button was chosen last on this device: 'conversation' (spoken turns are sent by
// themselves) or 'input' (speech is written into the input field). Kept in localStorage. The long press of the button
// writes it (features/voice/micPress.js).
import { createStore } from './_store.js'

const LS_KEY = 'cpc_v1_mic_mode'
export const MIC_MODES = ['conversation', 'input']

function initial() {
  try {
    const saved = localStorage.getItem(LS_KEY)
    if (MIC_MODES.includes(saved)) return saved
  } catch { /* no localStorage (private mode and the like) */ }
  return 'conversation'
}

const store = createStore({ mode: initial() }, { name: 'micMode' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

export function setMicMode(mode) {
  if (!MIC_MODES.includes(mode)) return
  store.setState((prev) => (prev.mode === mode ? prev : { mode }))
  try { localStorage.setItem(LS_KEY, mode) } catch { /* ignore */ }
}
