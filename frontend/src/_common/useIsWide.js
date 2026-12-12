// Whether the element in `ref` is at least `minWidth` px wide, now and as its width changes.

import { useLayoutEffect, useState } from 'react'

export function useIsWide(ref, minWidth) {
  const [isWide, setIsWide] = useState(false)
  useLayoutEffect(() => {
    const element = ref.current
    const measure = () => setIsWide(element.clientWidth >= minWidth)
    measure()
    if (typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [ref, minWidth])
  return isWide
}
