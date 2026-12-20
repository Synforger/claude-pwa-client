// The source of a code block with its tokens coloured. Loaded by grammars.js when a reply holds a language it colours,
// and drawn by CodeBlock.jsx inside the block's own <pre>.

import { PrismLight } from 'react-syntax-highlighter'
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism'

export function addGrammar(name, grammar) {
  PrismLight.registerLanguage(name, grammar)
}

// The frame, the font and the plain text colour stay those of the block; the style gives the tokens their colours only.
const BareFrame = ({ children }) => <>{children}</>

export default function ColouredSource({ grammar, source }) {
  return (
    <PrismLight language={grammar} style={oneDark} PreTag={BareFrame} codeTagProps={{ className: `language-${grammar}` }}>
      {source}
    </PrismLight>
  )
}
