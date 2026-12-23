// What the input-only listening looks at to learn that its microphone stopped while the screen was away: when it is
// worth looking, what the pieces of sound and the track show, and the line of the record. voiceInput.js opens the
// parts again.
//
// Any one sign counts (`stoppedSigns`): no piece arrives, every piece that arrives is exactly 0, the track has ended,
// or it stays muted. Which of these iOS does when it takes the microphone away is not known, and a track that ended
// still sends pieces of silence (the Web Audio specification), so one sign alone would miss it.

import { apiFetch } from '../../transport/http.ts'

// How long the microphone is watched before judging. A piece is 32 ms (512 samples at 16 kHz), so a running
// microphone delivers about 30 in this time; the length is room for the sound to start running again after a return.
export const PIECE_WAIT_MS = 1000
// A piece counts when it came within this long before the judgement: pieces held back while the screen was away may
// be handed over at the moment of the return, and they say nothing about the microphone now.
export const PIECE_RECENT_MS = 500

export const isSeen = () => document.visibilityState === 'visible'

// Keeps what the pieces of sound show.
export function createPieceClock() {
  let last = -Infinity
  let came = false      // a piece arrived during the wait
  let sounded = false   // one of them held a sample that is not 0
  return {
    piece(samples) {
      last = Date.now()
      came = true
      if (!sounded) sounded = samples.some((sample) => sample !== 0)
    },
    // Wait PIECE_WAIT_MS, then: `recent` a piece came shortly before now, `silent` pieces came and all were exactly 0.
    async watch() {
      came = false
      sounded = false
      await new Promise((resolve) => setTimeout(resolve, PIECE_WAIT_MS))
      return { recent: Date.now() - last <= PIECE_RECENT_MS, silent: came && !sounded }
    },
  }
}

// The signs that the microphone stopped, read after a wait (none: it runs). `heard` is what `watch` gave.
export function stoppedSigns(heard, track) {
  return [
    !heard.recent && 'no-pieces',
    heard.silent && 'silent',
    track?.readyState === 'ended' && 'ended',
    track?.muted && 'muted',
  ].filter(Boolean)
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
