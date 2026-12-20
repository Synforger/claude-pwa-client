// Draws a TeX source as HTML with KaTeX. Loaded, with KaTeX's style and fonts, when a reply holds math (MathTex.jsx).

import katex from 'katex'
import 'katex/dist/katex.min.css'
import './math.css'

// the largest size, in em, a source may ask for
const MAX_SIZE_EM = 50

/** The HTML of a formula, or null when the source cannot be drawn. */
export default function renderTex(tex, display) {
  try {
    return katex.renderToString(tex, {
      displayMode: display, throwOnError: true, trust: false, strict: 'ignore', maxSize: MAX_SIZE_EM,
    })
  } catch {
    return null
  }
}
