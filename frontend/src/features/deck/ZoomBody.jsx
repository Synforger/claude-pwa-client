// The part of a screen that is drawn larger and smaller (CSS `zoom: var(--deck-zoom, 1)`, as the kanban's board is): what is seen is the screen of zoom 1 as large as the number says, and its words run on
// over the width that leaves them. It stands in a `ZoomPane.jsx`, and takes the class of the screen's own layout (a column with a gap) so that its rows keep the screen's layout. It tells the frame which
// element scrolls it, so that a move of the zoom keeps what is under the fingers where it was.

import { useLayoutEffect, useRef } from 'react'
import { useZoomPane } from './ZoomContext.js'

/** The nearest element round `element` that scrolls up and down (the Deck screen's view, or the body of the sheet). */
function scrollParentOf(element) {
  for (let parent = element.parentElement; parent; parent = parent.parentElement) {
    const { overflowY } = getComputedStyle(parent)
    if (overflowY === 'auto' || overflowY === 'scroll') return parent
  }
  return null
}

/** @param {{ className?: string, children: import('react').ReactNode }} props the other props go on the element */
export default function ZoomBody({ className = '', children, ...rest }) {
  const { scrollerRef } = useZoomPane()
  const ref = useRef(null)
  useLayoutEffect(() => { scrollerRef.current = scrollParentOf(ref.current) }, [scrollerRef])
  return <div ref={ref} className={`deck-zoom-body${className ? ` ${className}` : ''}`} {...rest}>{children}</div>
}
