// A button that opens a box when it is held (the volume of 🔊, the two ways of 🎙; VoiceButtons). A short press calls
// onPress. The click that ends a long press, and the click that closes the box again, do not count. A press outside the
// box closes it.
import { useEffect, useRef, useState } from 'react'

// How long the button is held for the box (shown before iOS shows its own menu of a long press)
export const LONG_PRESS_MS = 450
// A click this soon after a press that closed the box belongs to that press
const CLOSING_CLICK_MS = 1000

// holds = false leaves the button a plain one (a long press counts as a press)
// -> { open, close(), boxRef, buttonRef, handlers } (the box takes boxRef, the button buttonRef and handlers)
export function useHoldMenu({ onPress, holds = true }) {
  const [open, setOpen] = useState(false)
  const press = useRef({ timer: null, long: false, closedAt: 0 })
  const boxRef = useRef(null)
  const buttonRef = useRef(null)
  useEffect(() => {
    if (!open) return undefined
    const closeOutside = (e) => {
      if (boxRef.current?.contains(e.target)) return
      if (buttonRef.current?.contains(e.target)) press.current.closedAt = Date.now()
      setOpen(false)
    }
    document.addEventListener('pointerdown', closeOutside, true)
    return () => document.removeEventListener('pointerdown', closeOutside, true)
  }, [open])
  const startPress = () => {
    press.current.long = false
    clearTimeout(press.current.timer)
    if (holds) press.current.timer = setTimeout(() => { press.current.long = true; setOpen(true) }, LONG_PRESS_MS)
  }
  const endPress = () => clearTimeout(press.current.timer)
  return {
    open,
    close: () => setOpen(false),
    boxRef,
    buttonRef,
    handlers: {
      onClick: () => {
        const closing = Date.now() - press.current.closedAt < CLOSING_CLICK_MS
        press.current.closedAt = 0
        if (press.current.long || closing) { press.current.long = false; return }
        onPress()
      },
      onPointerDown: startPress,
      onPointerUp: endPress,
      onPointerLeave: endPress,
      onPointerCancel: endPress,
      onContextMenu: (e) => e.preventDefault(),
    },
  }
}
