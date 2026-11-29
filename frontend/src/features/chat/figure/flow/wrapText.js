// Breaks the words of a flow chart's box into lines that fit its width. Called by layoutFlow.js.

// a line does not begin with one of these
const CLOSERS = /^[、。，．,.!?！？)）」』】\]}]/
// one full-width character, a run of other characters, or a run of spaces
const PIECES = /[\u2e80-\uffff]|[^\s\u2e80-\uffff]+|\s+/g

// `measure(text)` gives a width in px; no line is wider than `max`, but for a closing mark kept with its word.
export function wrapText(text, max, measure) {
  const lines = []
  let line = ''
  const breakLine = () => {
    if (line.trim() !== '') lines.push(line.trimEnd())
    line = ''
  }
  for (const piece of text.match(PIECES) ?? []) {
    if (measure(line + piece) <= max || CLOSERS.test(piece)) {
      line += piece
      continue
    }
    breakLine()
    if (piece.trim() === '') continue
    // a word wider than a line is cut where the line is full
    for (const char of piece) {
      if (line !== '' && measure(line + char) > max) breakLine()
      line += char
    }
  }
  breakLine()
  return lines.length > 0 ? lines : ['']
}
