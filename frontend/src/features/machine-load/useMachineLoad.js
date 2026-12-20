// Reads `GET /machine-load` for the machine's load band: once when the screen comes to the front and every minute
// while it stays there. The load watch writes its file once a minute, so a faster read would only show the same file.
// Nothing is read while the screen is hidden. A failed read keeps the last answer, so a network blip does not make
// the band blink; the backend itself answers `unknown` when the watch's file is stale.

import { useEffect, useState } from 'react'
import { apiFetch } from '../../_common/api.js'

export const READ_INTERVAL_MS = 60_000

/** The last answer of `GET /machine-load`, or null before the first answer. */
export function useMachineLoad() {
  const [answer, setAnswer] = useState(null)
  useEffect(() => {
    if (typeof document === 'undefined') return undefined
    let isMounted = true
    let timer = null
    const read = async () => {
      try {
        const response = await apiFetch('/machine-load')
        if (!response.ok) return
        const body = await response.json()
        if (isMounted) setAnswer(body)
      } catch {
        // A failed read keeps the last answer (see the file's head)
      }
    }
    const start = () => {
      if (timer != null) return
      read()
      timer = setInterval(read, READ_INTERVAL_MS)
    }
    const stop = () => {
      if (timer != null) { clearInterval(timer); timer = null }
    }
    const onVisibility = () => { document.hidden ? stop() : start() }
    if (!document.hidden) start()
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      isMounted = false
      stop()
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [])
  return answer
}
