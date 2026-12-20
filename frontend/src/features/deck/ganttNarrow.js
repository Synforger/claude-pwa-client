// Whether the gantt stands in a narrow view (the list's own width, as the CSS's `@container (max-width: 680px)` reads it), and the choice the operator keeps on
// this device of showing the title column there. A narrow view with no column writes each row's title beside its bar (see GanttRow.jsx).

import { useCallback, useLayoutEffect, useState } from 'react'
import { lsGet, lsSet } from '../../_common/storage.js'

// The widest the list is when the gantt counts it narrow: the same 680 px as the `@container` rules of Gantt.css.
export const NARROW_MAX_PX = 680
export const TABLE_KEY = 'deck.gantt.table'

/** The width of the content of `element` in pixels (what a container query reads), 0 where nothing is measured (no layout). */
const contentWidth = (element) => {
  const style = getComputedStyle(element)
  return element.clientWidth - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0)
}

/** Whether the element in `ref` is narrow now and as its width changes; an element that is not measured (width 0) is not narrow. */
export function useIsNarrow(ref) {
  const [narrow, setNarrow] = useState(false)
  useLayoutEffect(() => {
    const element = ref.current
    if (!element) return undefined
    const measure = () => {
      const width = contentWidth(element)
      setNarrow(width > 0 && width <= NARROW_MAX_PX)
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [ref])
  return narrow
}

/** → `[shown, set]`: whether the operator chose the title column in a narrow view, kept on this device. */
export function useTableChoice() {
  const [shown, setShown] = useState(() => lsGet(TABLE_KEY, false) === true)
  const set = useCallback((next) => {
    setShown(next)
    lsSet(TABLE_KEY, next)
  }, [])
  return [shown, set]
}
