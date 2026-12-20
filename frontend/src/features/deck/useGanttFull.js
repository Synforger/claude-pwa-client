// The gantt's full screen: whether the chart stands alone over the whole screen, and the hand that shuts it. It is only the view's own state: it is not kept on the device, so a screen opened
// again is the ordinary one. Used by GanttView.jsx.

import { useCallback, useEffect, useState } from 'react'

/**
 * Whether the gantt is full screen, and the switch of it. Escape ends the full screen first, before the Deck screen's own Escape (which would shut the whole Deck).
 * @returns {[boolean, () => void]}
 */
export function useGanttFull() {
  const [full, setFull] = useState(false)
  const toggle = useCallback(() => setFull((was) => !was), [])
  useEffect(() => {
    if (!full) return undefined
    const onKey = (event) => {
      if (event.key !== 'Escape' && event.key !== 'Esc') return
      event.stopImmediatePropagation()
      setFull(false)
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [full])
  return [full, toggle]
}
