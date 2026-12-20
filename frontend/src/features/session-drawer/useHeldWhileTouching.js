// Holds a value still while a finger (or the pointer) is on an element or it is being scrolled, and lets the newest value
// through once it has been left alone for a while. The conversation list uses it for the order of its rows, so a row
// never moves under the finger that is about to tap it.
import { useCallback, useEffect, useRef, useState } from 'react'

/** How long the element must be left alone (no press, no scroll) before the held value is let go (ms). */
export const RELEASE_AFTER_MS = 1000

/**
 * @param {T} value the live value
 * @param {{current: HTMLElement|null}} elementRef the element a press or a scroll on which holds the value
 * @returns {[T, () => void]} the value to use (the one held while the element is in use, else the live one), and a
 *   function that lets the live value through at once (for a change the operator made on purpose)
 */
export function useHeldWhileTouching(value, elementRef, releaseAfterMs = RELEASE_AFTER_MS) {
  const [held, setHeld] = useState(null)         // { value } while held, else null
  const liveRef = useRef(value)
  useEffect(() => { liveRef.current = value }, [value])
  const timerRef = useRef(null)

  const hold = useCallback(() => {
    clearTimeout(timerRef.current)
    timerRef.current = null
    setHeld(prev => prev ?? { value: liveRef.current })
  }, [])
  const releaseSoon = useCallback(() => {
    clearTimeout(timerRef.current)
    timerRef.current = setTimeout(() => { timerRef.current = null; setHeld(null) }, releaseAfterMs)
  }, [releaseAfterMs])
  const releaseNow = useCallback(() => {
    clearTimeout(timerRef.current)
    timerRef.current = null
    setHeld(null)
  }, [])

  useEffect(() => {
    const element = elementRef.current
    if (!element) return undefined
    const press = () => hold()
    const leave = () => releaseSoon()
    const scroll = () => { hold(); releaseSoon() }
    element.addEventListener('pointerdown', press)
    element.addEventListener('pointerup', leave)
    element.addEventListener('pointercancel', leave)
    element.addEventListener('scroll', scroll, { passive: true })
    return () => {
      element.removeEventListener('pointerdown', press)
      element.removeEventListener('pointerup', leave)
      element.removeEventListener('pointercancel', leave)
      element.removeEventListener('scroll', scroll)
      clearTimeout(timerRef.current)
    }
  }, [elementRef, hold, releaseSoon])

  return [held ? held.value : value, releaseNow]
}
