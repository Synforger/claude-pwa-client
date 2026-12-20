// Whether the backend is starting the claude of a tab now: `waking` (the answer of "to the conversation" came at once and the start goes on in the
// background), `failed` (the start did not come through), null for any other tab. The backend says it for every tab in the overview (`wake`), which
// is replayed to a late subscriber, so a screen that moves to a tab already being woken reads it at once.

import { useEffect, useState } from 'react'
import { overviewSse } from '../../transport/select.ts'

/** @param {string | null | undefined} sid the tab
 *  @returns {'waking' | 'failed' | null} */
export function useTabWake(sid) {
  const [wake, setWake] = useState(null)
  useEffect(() => {
    setWake(null)
    if (!sid) return undefined
    return overviewSse.subscribe((payload) => setWake(wakeOf(payload, sid)))
  }, [sid])
  return wake
}

/** What one overview snapshot says of the tab's wake. */
export function wakeOf(payload, sid) {
  const wake = payload?.[sid]?.wake
  return wake === 'waking' || wake === 'failed' ? wake : null
}
