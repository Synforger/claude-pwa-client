// What the operator pressed open or shut in the gantt: a heading by its head, the requests of a task by its folded line. Each press is kept for this screen only (a screen read again starts from "open at first"), and goes before what
// the "open at first" choices say (`ganttLines.js` reads it first). The jump of a folded line ("also in N other places") opens the headings above the row's own place and goes there. Used by GanttView.jsx.

import { useCallback, useMemo, useState } from 'react'

const FLASH_MS = 1600

/** @param {import('react').RefObject<HTMLElement>} containerRef the element that holds the lines (the jump looks for the line in it) */
export function useGanttFolds(containerRef) {
  const [pressed, setPressed] = useState(() => new Map())
  /** Press a fold: `open` is whether what is under it shows now, so a press turns it the other way. */
  const toggle = useCallback((key, open) => setPressed((was) => new Map(was).set(key, !open)), [])
  const jump = useCallback((keys, homeId) => {
    setPressed((was) => {
      const next = new Map(was)
      for (const key of keys) next.set(key, true)
      return next
    })
    requestAnimationFrame(() => {
      const target = containerRef.current?.querySelector(`[data-line-id="${homeId}"]`)
      if (!target) return
      target.scrollIntoView?.({ block: 'center' })
      target.classList.add('deck-table-flash')
      setTimeout(() => target.classList.remove('deck-table-flash'), FLASH_MS)
    })
  }, [containerRef])
  return useMemo(() => ({ pressed, toggle, jump }), [pressed, toggle, jump])
}
