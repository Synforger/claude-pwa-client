// The part of a face a tag of the band asked for: the face scrolls to it and marks it for a moment. Used by the faces of the task seat (ViewFace.jsx) and of "your turn" (turn/TurnFace.jsx).

import { useEffect } from 'react'

const CALLED_MS = 1600

/**
 * @param {import('react').RefObject<HTMLElement>} faceRef the face
 * @param {string | null} part the `data-part` the tag stands for (null: none was asked)
 */
export function usePartCall(faceRef, part) {
  useEffect(() => {
    const target = part ? faceRef.current?.querySelector(`[data-part="${part}"]`) : null
    if (!target) return undefined
    target.scrollIntoView?.({ block: 'nearest' })
    target.classList.add('deck-display-part-called')
    const timer = setTimeout(() => target.classList.remove('deck-display-part-called'), CALLED_MS)
    return () => clearTimeout(timer)
  }, [part, faceRef])
}
