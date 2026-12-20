// Which fenced code blocks of a reply are drawn as figures. Read by the renderer (= what to draw) and by the folding of
// long replies (= the source of a figure is not text to read, so it does not count towards the length).

export const FIGURE_LANGUAGES = ['chart', 'svg', 'flow']

const FENCE = /^ {0,3}(`{3,}|~{3,})(.*)$/

// For each line of `text`, whether it belongs to a closed figure block (= its fences included). A block that is never
// closed stays ordinary text, so a reply that runs away inside one still folds.
export function figureLines(text) {
  const lines = text.split('\n')
  const marked = lines.map(() => false)
  let open = null   // { mark, start, figure }
  lines.forEach((line, i) => {
    const match = FENCE.exec(line)
    if (!match) return
    const [, mark, rest] = match
    if (open == null) {
      if (mark[0] === '`' && rest.includes('`')) return
      open = { mark, start: i, figure: FIGURE_LANGUAGES.includes(rest.trim().split(/\s+/)[0]) }
    } else if (mark[0] === open.mark[0] && mark.length >= open.mark.length && rest.trim() === '') {
      if (open.figure) marked.fill(true, open.start, i + 1)
      open = null
    }
  })
  return marked
}

export function lengthWithoutFigures(text) {
  const marked = figureLines(text)
  return text.split('\n').reduce((sum, line, i) => (marked[i] ? sum : sum + line.length + 1), -1)
}
