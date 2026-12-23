// The microphone of the iPhone app (plugin MicInput), for the input-only listening. Inside the app the sound must not
// be opened by the screen: `getUserMedia` and `AudioContext` make WebKit set its own sound settings, which stop the
// sound of other apps. So the app records and hands the sound over in pieces, and says when it closed and opened the
// microphone again (the screen out of sight, a phone call, another route of the sound). Each time it stops, what the app
// counted about the microphone goes into the record of the backend.
//
// A browser, the PWA and an older app have no MicInput, and open the microphone themselves. So does an app whose MicInput
// has no `status`: the first version of it took the change made by its own opening for a change of the sound route, and
// opened the microphone again without end (about every 0.6 s, with no sound in between).

import { apiFetch } from '../../transport/http.ts'

// The plugin inside an app that has it in a version that works, else null.
export function appMicPlugin() {
  const cap = typeof window !== 'undefined' ? window.Capacitor : null
  const plugin = cap?.isNativePlatform?.() ? cap.Plugins?.MicInput : null
  return typeof plugin?.status === 'function' ? plugin : null
}

// The samples of a piece: the app sends the bytes of 32-bit floats as base64.
export function decodePiece(base64) {
  const binary = atob(base64)
  const bytes = new Uint8Array(binary.length)
  for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index)
  return new Float32Array(bytes.buffer)
}

let latest = 0

// One listening on the microphone of the app.
//   onState({ state, reason })   'paused' / 'resumed' / 'closed' (by the app, not by `stop`)
// Gives:
//   pieces(listener) -> unsubscribe    each piece of sound, as a Float32Array
//   start() -> Promise                 open the microphone; rejects with `code` 'denied' or 'call_running'
//   stop() -> Promise                  close it and drop the listeners; resolves once the app has closed it, and safe
//                                      to call again. Records `stopped` when the microphone had been opened
export function createAppMic(plugin, { onState }) {
  const listeners = new Set()
  // the app closes the microphone when nobody listens for the pieces, so the listeners come before `start`
  const added = [
    plugin.addListener('piece', ({ samples }) => {
      const piece = decodePiece(samples)
      for (const listener of listeners) listener(piece)
    }),
    plugin.addListener('state', (event) => onState(event)),
  ]
  let closing = null
  let opened = false
  latest += 1
  const mine = latest
  return {
    pieces(listener) {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
    async start() {
      await plugin.start()
      opened = true
      // stopped while the app was opening it (the question about the microphone, say): close it again, unless a newer
      // listening holds it now
      if (closing && mine === latest) await plugin.stop()
    },
    stop() {
      if (closing) return closing
      listeners.clear()
      // asked before the close, so that a newer listening cannot have started its counts over yet
      if (opened) reportStopped(plugin)
      closing = plugin.stop().catch((error) => console.warn('[voice] could not close the microphone of the app:', error))
      for (const handle of added) Promise.resolve(handle).then((found) => found?.remove?.()).catch(() => {})
      return closing
    },
  }
}

// One line in the record of the backend about the microphone of the app (no sound and no words).
export function reportAppMic(event, reason, counts) {
  const jsonBody = { stage: 'voice-input:app', event, reason, ...counts }
  apiFetch('/log/sw', { method: 'POST', jsonBody, keepalive: true }).catch(() => {})
}

function reportStopped(plugin) {
  plugin.status()
    .then(({ open, opens, restarts, pieces, lastTrigger, openMs } = {}) =>
      reportAppMic('stopped', undefined, { open, opens, restarts, pieces, lastTrigger, openMs }))
    .catch((error) => console.warn('[voice] could not ask the app about its microphone:', error))
}
