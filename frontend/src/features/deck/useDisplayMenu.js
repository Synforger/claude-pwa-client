// The opening and shutting of the "Display" menu of a bar: the button opens the face under the bar and shuts it again, and so does a press outside
// the face or the Escape key. Used by TaskBar.jsx and CalendarBar.jsx.

import { useCallback, useRef, useState } from 'react'
import { useEscape } from '../../_common/useEscape.js'
import { useOutsideClick } from '../../_common/useOutsideClick.js'

/** @returns {{ open: boolean, toggle: () => void, buttonRef: import('react').RefObject<HTMLElement>, faceRef: import('react').RefObject<HTMLElement> }} */
export function useDisplayMenu() {
  const [open, setOpen] = useState(false)
  const buttonRef = useRef(null)
  const faceRef = useRef(null)
  const close = useCallback(() => setOpen(false), [])
  // The button is outside the face but toggles it itself, so a press on it is not "outside".
  const isButton = useCallback((target) => !!buttonRef.current?.contains(target), [])
  useOutsideClick(faceRef, close, { enabled: open, ignore: isButton })
  // Escape shuts the face only: it is heard on `document`, before `window` where the Deck screen listens to close itself, and stopped there.
  useEscape((event) => { event.stopPropagation(); close() }, { enabled: open, target: document })
  return { open, toggle: useCallback(() => setOpen((was) => !was), []), buttonRef, faceRef }
}
