// One formula of an agent's reply. Used by features/chat/MessageRenderer.jsx. Until the math part is loaded, and for a
// source it cannot draw, what the reply showed before stays (`children`).

import { useMemo } from 'react'
import { useLazyModule } from '../useLazyModule.js'

const loadTex = () => import('./renderTex.js').then((module) => module.default)

export default function MathTex({ tex, display, children }) {
  const renderTex = useLazyModule('tex', loadTex)
  const html = useMemo(() => renderTex?.(tex, display) ?? null, [renderTex, tex, display])
  if (html == null) return children
  // KaTeX builds this markup from the source and escapes it; commands that add links or HTML are off (renderTex.js).
  return <span className={display ? 'math-tex display' : 'math-tex'} dangerouslySetInnerHTML={{ __html: html }} />
}
