// What the operator pressed open or shut in the gantt: a heading by its head, the requests of a task by its folded line. Each press is kept for this screen only (a screen read again starts from "open at first"), and goes before what
// the "open at first" choices say (`ganttLines.js` reads it first). Used by GanttView.jsx.

import { useCallback, useMemo, useState } from 'react'

export function useGanttFolds() {
  const [pressed, setPressed] = useState(() => new Map())
  /** Press a fold: `open` is whether what is under it shows now, so a press turns it the other way. */
  const toggle = useCallback((key, open) => setPressed((was) => new Map(was).set(key, !open)), [])
  return useMemo(() => ({ pressed, toggle }), [pressed, toggle])
}
