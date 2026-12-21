// The folds of the headings of one table, and the step that opens the headings above a row's own place and goes there (the press on "also in N other places"). Used by the task table and by "your turn".

import { useCallback, useMemo, useState } from 'react'

const FLASH_MS = 1600

/** @param {import('react').RefObject<HTMLElement>} containerRef the element that holds the table's lines (the jump looks for the line in it) */
export function useHeadingFolds(containerRef) {
  const [shut, setShut] = useState(() => new Set())
  const toggle = useCallback((id) => setShut((was) => { const next = new Set(was); if (next.has(id)) next.delete(id); else next.add(id); return next }), [])
  const jump = useCallback((homePath, homeId) => {
    setShut((was) => (homePath.some((id) => was.has(id)) ? new Set([...was].filter((id) => !homePath.includes(id))) : was))
    requestAnimationFrame(() => {
      const target = containerRef.current?.querySelector(`[data-line-id="${homeId}"]`)
      if (!target) return
      target.scrollIntoView?.({ block: 'center' })
      target.classList.add('deck-table-flash')
      setTimeout(() => target.classList.remove('deck-table-flash'), FLASH_MS)
    })
  }, [containerRef])
  return useMemo(() => ({ shut, toggle, jump }), [shut, toggle, jump])
}

