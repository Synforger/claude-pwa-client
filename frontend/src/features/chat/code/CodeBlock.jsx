// A code block of a reply: the language its fence says, the source with its tokens coloured, and a button that copies
// it. Used by features/chat/MessageRenderer.jsx.

import { createElement, useCallback, useRef, useState } from 'react'
import { useT } from '../../../i18n/t.js'
import { useLazyModule } from '../useLazyModule.js'
import { grammarName, loadColouring } from './grammars.js'
import './CodeBlock.css'

// A longer source stays one colour: colouring makes about one element for every two characters (about 160 ms for
// 20,000 characters on a Mac, against 1 ms plain).
export const COLOURED_MAX_CHARS = 20_000

// `plain` leaves the source uncoloured (a reply still arriving would be coloured again at every step).
export default function CodeBlock({ language, source, plain, children }) {
  const t = useT()
  const ref = useRef(null)
  const grammar = !plain && language && source.length <= COLOURED_MAX_CHARS ? grammarName(language) : null
  const colouring = useLazyModule(grammar, loadColouring) // the component that draws the colours, once loaded
  const [state, setState] = useState('idle') // 'idle' | 'copied' | 'failed'
  const timerRef = useRef(null)
  // Copies the text of the block. A refusal (or a page without the clipboard) is logged and shows ✗ for a moment.
  const onCopy = useCallback(async (e) => {
    e.stopPropagation()
    const text = ref.current?.textContent ?? ''
    try {
      await navigator.clipboard.writeText(text)
      setState('copied')
    } catch (err) {
      console.error('copy failed', err)
      setState('failed')
    }
    clearTimeout(timerRef.current)
    timerRef.current = setTimeout(() => setState('idle'), 1500)
  }, [])
  return (
    <div className={language ? 'md-code-wrap named' : 'md-code-wrap'}>
      {language && <div className="md-code-language">{language}</div>}
      <pre ref={ref} className="md-code">
        {colouring ? createElement(colouring, { grammar, source }) : children}
      </pre>
      <button
        type="button"
        className="md-code-copy"
        onClick={onCopy}
        aria-label={t('code.copy')}
      >
        {state === 'copied' ? '✓' : state === 'failed' ? '✗' : 'copy'}
      </button>
    </div>
  )
}
