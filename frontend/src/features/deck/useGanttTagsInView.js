// The hook that keeps the tags of the gantt in view (`ganttTagsInView.js`): after each drawing, when the frame is scrolled and when the frame changes its size.

import { useEffect, useLayoutEffect } from 'react'
import { keepTagsInView } from './ganttTagsInView.js'

/**
 * @param {{ current: HTMLElement | null }} scrollRef the frame that scrolls the chart sideways
 */
export function useGanttTagsInView(scrollRef) {
  // every drawing: the rows, the width and the zoom decide where the tags stand
  useLayoutEffect(() => {
    if (scrollRef.current) keepTagsInView(scrollRef.current)
  })
  useEffect(() => {
    const scroller = scrollRef.current
    if (!scroller) return undefined
    let frameId = 0
    const place = () => {
      cancelAnimationFrame(frameId)
      frameId = requestAnimationFrame(() => keepTagsInView(scroller))
    }
    scroller.addEventListener('scroll', place, { passive: true })
    const resize = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(place)
    resize?.observe(scroller)
    return () => {
      cancelAnimationFrame(frameId)
      scroller.removeEventListener('scroll', place)
      resize?.disconnect()
    }
  }, [scrollRef])
}
