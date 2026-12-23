// What the input-only listening looks at to learn that its microphone stopped while the screen was away: when it is
// worth looking, whether pieces of sound still arrive, and the line of the record. voiceInput.js opens the parts again.
//
// Only the arrival of pieces decides. How iOS sets the flags of a track (`muted`, `readyState`) when it takes the
// microphone away is not known, so they are recorded and not judged by.

import { apiFetch } from '../../transport/http.ts'

// How long the pieces of sound are waited for before judging. A piece is 32 ms (512 samples at 16 kHz), so a running
// microphone delivers about 30 in this time; the length is room for the sound to start running again after a return.
export const PIECE_WAIT_MS = 1000
// A piece counts when it came within this long before the judgement: pieces held back while the screen was away may
// be handed over at the moment of the return, and they say nothing about the microphone now.
export const PIECE_RECENT_MS = 500

export const isSeen = () => document.visibilityState === 'visible'

// Keeps when the last piece of sound came.
export function createPieceClock() {
  let last = -Infinity
  return {
    piece() { last = Date.now() },
    async arrive() {
      await new Promise((resolve) => setTimeout(resolve, PIECE_WAIT_MS))
      return Date.now() - last <= PIECE_RECENT_MS
    },
  }
}

// Calls `onReturn('visible' | 'foreground')` when the screen is seen again (the page event and the one of
// transport/lifecycle.ts, which may both come for one return) and `onAway()` when it goes out of sight. Returns the
// function that stops watching.
export function watchReturn({ onReturn, onAway }) {
  const changed = () => { if (isSeen()) onReturn('visible'); else onAway() }
  const foreground = () => { if (isSeen()) onReturn('foreground') }
  document.addEventListener('visibilitychange', changed)
  window.addEventListener('cpc:fg', foreground)
  return () => {
    document.removeEventListener('visibilitychange', changed)
    window.removeEventListener('cpc:fg', foreground)
  }
}

// One line in the record of the backend about a look (no sound and no words). keepalive: the screen may go away again
// right after.
export function reportReturn(found) {
  apiFetch('/log/sw', { method: 'POST', jsonBody: { stage: 'voice-input:return', ...found }, keepalive: true })
    .catch(() => {})
}
