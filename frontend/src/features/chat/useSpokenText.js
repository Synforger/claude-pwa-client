// Adds the sentences of the input-only listening (state/spokenText.js) to the drafts, and marks each such draft as
// filled by voice. The draft in the field is changed in the field; any other draft in the input dict. While a
// conversion of the keyboard is open in the field nothing is added there: WebKit loses its candidates when the text
// under it is replaced. Called by ChatInput.
import { useCallback, useEffect, useRef } from 'react'
import { flushSync } from 'react-dom'
import { subscribe, getSnapshot, takeSpoken } from '../../state/spokenText.js'
import { markDraftVoice } from '../../state/draftVoice.js'
import { joinSpoken } from './joinSpoken.js'

// -> `applyLater()`: add what waits, after the field has drawn what just happened to it (a conversion closing)
export function useSpokenText({ activeSid, textareaRef, composingRef, setText, setInput }) {
  const shownRef = useRef(activeSid)
  useEffect(() => { shownRef.current = activeSid }, [activeSid])

  const apply = useCallback(() => {
    for (const sid of Object.keys(getSnapshot())) {
      const field = textareaRef.current
      if (sid === shownRef.current && field) {
        if (composingRef.current) continue
        const next = takeSpoken(sid).reduce(joinSpoken, field.value)
        // drawn at once, so the next sentence is added behind this one
        flushSync(() => setText(next))
        if (document.activeElement === field) field.setSelectionRange(next.length, next.length)
        field.scrollTop = field.scrollHeight
      } else {
        const said = takeSpoken(sid)
        setInput((prev) => ({ ...prev, [sid]: said.reduce(joinSpoken, prev[sid] || '') }))
      }
      markDraftVoice(sid)
    }
  }, [textareaRef, composingRef, setText, setInput])

  const applyLater = useCallback(() => { setTimeout(apply, 0) }, [apply])

  useEffect(() => subscribe(apply), [apply])
  // a tab moved to, or a field mounted again, may have sentences waiting for it
  useEffect(() => {
    const timer = setTimeout(apply, 0)
    return () => clearTimeout(timer)
  }, [activeSid, apply])

  return applyLater
}
