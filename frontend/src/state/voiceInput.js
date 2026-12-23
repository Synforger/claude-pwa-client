// The state of the input-only listening (speech written into the input field; features/voice/voiceInput.js). There is
// one for the whole screen, and it belongs to no tab.
//
//   phase:  what it does now (one of INPUT_PHASES; null while it is off)
//   sid:    the tab it was started from, whose listening door and settings it uses (null while it is off)
//   reason: one line that says why it stopped or did not start (null when there is nothing to say)

import { createStore } from './_store.js'

// 'starting' loading the parts / 'listening' / 'talking' the person speaks / 'hearing' the speech is being written out
export const INPUT_PHASES = ['starting', 'listening', 'talking', 'hearing']

const INITIAL = { phase: null, sid: null, reason: null }

const store = createStore(INITIAL, { name: 'voiceInput' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

// Whether words may be on their way into the input field, so that a reload of the screen would lose them: at every phase
// but the wait for speech. Waiting is no reason to keep an old screen, since the microphone is often left on for hours.
export function mayHoldWords() {
  const { phase } = getSnapshot()
  return phase !== null && phase !== 'listening'
}

export function setVoiceInputPhase(sid, phase) {
  const next = INPUT_PHASES.includes(phase) ? { phase, sid } : { phase: null, sid: null }
  store.setState((prev) => (prev.phase === next.phase && prev.sid === next.sid ? prev : { ...prev, ...next }))
}

export function setVoiceInputReason(reason) {
  store.setState((prev) => (prev.reason === (reason || null) ? prev : { ...prev, reason: reason || null }))
}

// For tests: back to INITIAL (the store is a module singleton).
export function _resetForTest() {
  store.setState(() => INITIAL)
}
