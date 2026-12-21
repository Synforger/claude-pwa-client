// A command (or any span the book wrote in backticks) with a button that copies it. Used by `RefPart.jsx`.

import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useT } from '../../../i18n/t.js'

const FEEDBACK_MS = 1500

/** @param {{ text: string }} props */
export default function RefCommand({ text }) {
  const t = useT()
  const [state, setState] = useState('idle') // 'idle' | 'copied' | 'failed'
  const timerRef = useRef(null)
  useEffect(() => () => clearTimeout(timerRef.current), [])

  const onCopy = useCallback(async (event) => {
    event.stopPropagation()
    try {
      await navigator.clipboard.writeText(text)
      setState('copied')
    } catch (error) {
      console.error('copy failed', error)
      setState('failed')
    }
    clearTimeout(timerRef.current)
    timerRef.current = setTimeout(() => setState('idle'), FEEDBACK_MS)
  }, [text])

  return (
    <span className="deck-ref-command" data-testid="deck-ref-command">
      <code>{text}</code>
      <button type="button" className="deck-ref-copy" onClick={onCopy} aria-label={t('code.copy')}>
        {state === 'copied' ? '✓' : state === 'failed' ? '✗' : '⧉'}
      </button>
    </span>
  )
}
