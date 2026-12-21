// Whether the gantt stands in a narrow view (the list's own width, as the CSS's `@container (max-width: 680px)` reads it), which is what the title column's width in pixels is told from where the zoom fits
// the chart to the screen (the CSS narrows the column by the same line). The column stands in a narrow view as in a wide one, only narrower.

import { useLayoutEffect, useState } from 'react'

// The widest the list is when the gantt counts it narrow: the same 680 px as the `@container` rules of Gantt.css.
export const NARROW_MAX_PX = 680

/** The width of the content of `element` in pixels (what a container query reads), 0 where nothing is measured (no layout). */
const contentWidth = (element) => {
  const style = getComputedStyle(element)
  return element.clientWidth - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0)
}

/** Whether the element in `ref` is narrow now and as its width changes; an element that is not measured (width 0) is not narrow. */
export function useNarrowView(ref) {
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
