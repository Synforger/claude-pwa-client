// Turns a block between two lines that hold only `$$` into a ```math fence, so that the lines inside are not read as
// Markdown (a line of a formula may begin with `-` or `+`). Used by features/chat/MessageRenderer.jsx for an agent's
// reply, whose code blocks draw a `math` fence as math.

import { isMathText } from './texSyntax.js'

const SIGN_LINE = /^( {0,3})\$\$[ \t]*$/
const CODE_FENCE = /^ {0,3}(`{3,}|~{3,})(.*)$/

// The line that closes the block opened at `from`, or -1: no code fence may start before it.
function closingLine(lines, from) {
  for (let i = from + 1; i < lines.length; i++) {
    if (SIGN_LINE.test(lines[i])) return i
    if (CODE_FENCE.test(lines[i])) return -1
  }
  return -1
}

export function mathFences(text) {
  if (!text.includes('$$')) return text
  const lines = text.split('\n')
  let fence = null // the mark of the code block the line is in
  for (let i = 0; i < lines.length; i++) {
    const [, mark, rest] = CODE_FENCE.exec(lines[i]) ?? []
    if (fence != null) {
      if (mark && mark[0] === fence[0] && mark.length >= fence.length && rest.trim() === '') fence = null
      continue
    }
    if (mark) {
      if (!(mark[0] === '`' && rest.includes('`'))) fence = mark
      continue
    }
    const open = SIGN_LINE.exec(lines[i])
    const end = open ? closingLine(lines, i) : -1
    if (end < 0) continue
    const tex = lines.slice(i + 1, end).join('\n').trim()
    if (tex === '' || !isMathText(tex)) continue
    lines[i] = `${open[1]}\`\`\`math`
    lines[end] = `${open[1]}\`\`\``
    i = end
  }
  return lines.join('\n')
}
