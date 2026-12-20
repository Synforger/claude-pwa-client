// The zoom of one screen of Deck: the number (kept on this device for the screen), and the hands that change it: two fingers on the screen (a pinch), Ctrl or ⌘ with the wheel
// (the trackpad's pinch is a wheel with Ctrl on, in the browsers; Safari on a Mac says it with its own gesture events), and the buttons (`ZoomButtons.jsx`).
//
// The element in `frameRef` takes the number as its CSS variable `--deck-zoom` and says how much to draw as `data-zoom-detail` (full | compact | dots, `zoomState.js`), written at once on
// each move, so that the screen under the fingers follows them. What React is told (`zoom`, which the drawing that needs the number in pixels reads, and what is kept on the device)
// follows a moment after the last move. `scrollerRef` is the element that scrolls, when the screen has one that holds the drawing as its first child: what stood under the fingers stays under them.

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { scrollToKeep, spread, wheelFactor } from '../../_common/textZoom.js'
import { clampZoom, detailOf, fitZoom, readZoom, stepZoom, writeZoom, zoomRange } from './zoomState.js'

export const ZOOM_VAR = '--deck-zoom'
// How long after the last move the number is told to React and kept.
const SETTLE_MS = 120

/** Slide `scroller` so that what stood under `anchor` (a point of the window) before the drawing changed (`before`: its first child's box) stands there after. */
function keepUnder(scroller, before, anchor) {
  const after = scroller.firstElementChild.getBoundingClientRect()
  scroller.scrollTop += scrollToKeep({ top: before.top, height: before.height }, { top: after.top, height: after.height }, anchor.y)
  scroller.scrollLeft += scrollToKeep({ top: before.left, height: before.width }, { top: after.left, height: after.width }, anchor.x)
}

/**
 * @param {string} screen one of `ZOOM_SCREENS`
 * @param {{ current: HTMLElement | null }} frameRef the screen's element: the fingers and the wheel are read here, and the number is written here
 * @param {{ scrollerRef?: { current: HTMLElement | null }, effective?: (zoom: number) => number }} [options]
 *   `effective` gives the zoom of the size the words are drawn at, for a screen whose size at 1 is not the size of its words (the week's); it is the zoom itself by default
 * @returns {{ zoom: number, canZoomIn: boolean, canZoomOut: boolean, zoomIn: () => void, zoomOut: () => void, set: (next: number) => void, redraw: () => void, reset: () => void, fitTo: (ratios: number[]) => void }}
 */
export function useZoom(screen, frameRef, { scrollerRef, effective } = {}) {
  const [zoom, setZoom] = useState(() => readZoom(screen))
  const zoomRef = useRef(zoom)
  const timerRef = useRef(0)
  const effectiveRef = useRef(effective)
  useEffect(() => { effectiveRef.current = effective }, [effective])

  const draw = useCallback((next) => {
    const frame = frameRef.current
    if (!frame) return
    frame.style.setProperty(ZOOM_VAR, String(next))
    frame.dataset.zoomDetail = detailOf(effectiveRef.current ? effectiveRef.current(next) : next)
  }, [frameRef])

  const redraw = useCallback(() => draw(zoomRef.current), [draw])

  // The number is on the screen before it is first drawn.
  useLayoutEffect(() => { draw(zoom) }, [draw, zoom])

  const settle = useCallback(() => {
    clearTimeout(timerRef.current)
    timerRef.current = setTimeout(() => {
      setZoom(zoomRef.current)
      writeZoom(screen, zoomRef.current)
    }, SETTLE_MS)
  }, [screen])
  useEffect(() => () => clearTimeout(timerRef.current), [])

  // `anchor` is where the fingers are ({ x, y } of the window): what stood there stays there.
  const change = useCallback((value, anchor) => {
    const next = clampZoom(screen, value)
    if (next === zoomRef.current) return
    const scroller = anchor ? scrollerRef?.current : null
    const before = scroller?.firstElementChild?.getBoundingClientRect() ?? null
    zoomRef.current = next
    draw(next)
    if (before) keepUnder(scroller, before, anchor)
    settle()
  }, [screen, scrollerRef, draw, settle])

  useEffect(() => {
    const frame = frameRef.current
    if (!frame) return undefined
    let pinch = null
    const onTouchStart = (event) => {
      if (event.touches.length === 2) pinch = { spread: spread(event.touches), zoom: zoomRef.current }
    }
    const onTouchMove = (event) => {
      if (!pinch || event.touches.length !== 2) return
      event.preventDefault()
      const [a, b] = event.touches
      change(pinch.zoom * spread(event.touches) / pinch.spread, { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 })
    }
    const onTouchEnd = () => { pinch = null }
    const onWheel = (event) => {
      if (!event.ctrlKey && !event.metaKey) return
      event.preventDefault()
      change(zoomRef.current * wheelFactor(event.deltaY, event.deltaMode), { x: event.clientX, y: event.clientY })
    }
    let gestureFrom = null
    const onGestureStart = (event) => { event.preventDefault(); gestureFrom = zoomRef.current }
    const onGestureChange = (event) => {
      if (gestureFrom === null) return
      event.preventDefault()
      change(gestureFrom * event.scale, { x: event.clientX, y: event.clientY })
    }
    const onGestureEnd = () => { gestureFrom = null }
    // A screen with a touch screen is read by the touches above, so the gesture events (which would say the same pinch again) are left alone there.
    const touchScreen = 'ontouchstart' in window
    frame.addEventListener('touchstart', onTouchStart, { passive: true })
    frame.addEventListener('touchmove', onTouchMove, { passive: false })
    frame.addEventListener('touchend', onTouchEnd)
    frame.addEventListener('touchcancel', onTouchEnd)
    frame.addEventListener('wheel', onWheel, { passive: false })
    if (!touchScreen) {
      frame.addEventListener('gesturestart', onGestureStart)
      frame.addEventListener('gesturechange', onGestureChange)
      frame.addEventListener('gestureend', onGestureEnd)
    }
    return () => {
      frame.removeEventListener('touchstart', onTouchStart)
      frame.removeEventListener('touchmove', onTouchMove)
      frame.removeEventListener('touchend', onTouchEnd)
      frame.removeEventListener('touchcancel', onTouchEnd)
      frame.removeEventListener('wheel', onWheel)
      frame.removeEventListener('gesturestart', onGestureStart)
      frame.removeEventListener('gesturechange', onGestureChange)
      frame.removeEventListener('gestureend', onGestureEnd)
    }
  }, [frameRef, change])

  const set = useCallback((next) => change(next, null), [change])
  const { min, max } = zoomRange(screen)
  return {
    zoom,
    canZoomIn: zoom < max,
    canZoomOut: zoom > min,
    zoomIn: useCallback(() => set(stepZoom(screen, zoomRef.current, 1)), [screen, set]),
    zoomOut: useCallback(() => set(stepZoom(screen, zoomRef.current, -1)), [screen, set]),
    set,
    redraw,
    reset: useCallback(() => set(1), [set]),
    fitTo: useCallback((ratios) => set(fitZoom(screen, ratios)), [screen, set]),
  }
}
