// What the band at the top of the conversation of a question's fork says of the question: the fork is marked with the row it holds (`deck_fork`,
// `<book>:<row id>`), and the row's title, conclusion, recommendation, candidates and due are read from the rows the Deck screen already holds, else from the
// book. Pure over the mark and the row, so the band can be drawn before the claude of the fork has said anything. Used by `useQuestionBrief.js` and `QuestionBand.jsx`.

const MARK = /^(.+):(\d+)$/

const clean = (text) => (typeof text === 'string' ? text.trim() : '')

/** The book and the row a `deck_fork` mark names, null for none. */
export function parseForkMark(mark) {
  const found = typeof mark === 'string' ? MARK.exec(mark) : null
  return found ? { book: found[1], id: Number(found[2]) } : null
}

/** The lines of a row the band shows, empty ones left out. `item` is a row as the backend sends it. */
export function briefOf(item) {
  const candidates = (Array.isArray(item.candidates) ? item.candidates : []).map(clean).filter(Boolean).join(' / ')
  const due = [item.due ? `due ${item.due}` : '', item.deadline ? `⚑ ${item.deadline}` : ''].filter(Boolean).join(' ')
  return { title: clean(item.title), conclusion: clean(item.conclusion), recommendation: clean(item.recommendation), candidates, due }
}
