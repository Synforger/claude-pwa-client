// The frame that gives a screen of Deck its zoom: it holds the screen's zoom (`useZoom.js`: the number kept on the device for the screen, two fingers, Ctrl or ⌘ with the wheel), writes `--deck-zoom` and
// `data-zoom-detail` on its own element, and tells what stands in it (`ZoomContext.js`). What is zoomed is `ZoomBody.jsx` (the part of the screen that is drawn larger and smaller; the screen's heading
// and its buttons stay as they are) and the buttons are `ZoomControl.jsx`, which the screen puts where its heading row has room. The scroll of the element the bodies stand in follows the zoom, so that what
// stood under the fingers stays under them.

import { createElement, useMemo, useRef } from 'react'
import { ZoomContext } from './ZoomContext.js'
import { useZoom } from './useZoom.js'
import './Zoom.css'

/**
 * @param {{ screen: string, frameRef?: { current: HTMLElement | null }, as?: string, className?: string, children: import('react').ReactNode }} props
 *   `screen` is one of `ZOOM_SCREENS`; `frameRef` is for a screen that measures its frame; `as` is the frame's element (a div by default); the other props (`data-testid` ...) go on the frame
 */
export default function ZoomPane({ screen, frameRef, as: Frame = 'div', className = '', children, ...rest }) {
  const ownRef = useRef(null)
  const ref = frameRef ?? ownRef
  // the bodies say which element scrolls them (`ZoomBody.jsx`)
  const scrollerRef = useRef(null)
  const zoom = useZoom(screen, ref, { scrollerRef, wholeScroller: true })
  const value = useMemo(() => ({ screen, zoom, scrollerRef }), [screen, zoom])
  return (
    <ZoomContext.Provider value={value}>
      {createElement(Frame, { ref, className: `deck-zoomable deck-zoom-pane${className ? ` ${className}` : ''}`, 'data-zoom-screen': screen, ...rest }, children)}
    </ZoomContext.Provider>
  )
}
