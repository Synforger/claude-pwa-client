// Asks again every `PEER_POLL_MS` while the screen is open and another machine is named: a write on that machine does not wake this
// machine's screen (nothing tells it), so its rows are read again on a clock. Put in the hook of each screen that shows them, which
// stands only while the screen is open.

import { useEffect } from 'react'

/** How often the other machines' rows are read again while a screen that shows them is open. */
export const PEER_POLL_MS = 30_000

/** @param {boolean} active whether another machine is named by the last read; @param {() => void} read reads everything again */
export function usePeerPoll(active, read) {
  useEffect(() => {
    if (!active) return undefined
    const timer = setInterval(read, PEER_POLL_MS)
    return () => clearInterval(timer)
  }, [active, read])
}
