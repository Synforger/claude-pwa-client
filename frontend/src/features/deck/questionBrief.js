// What the band at the top of the conversation of a question says of the question: the conversation is marked with the row it is about (a fork's `deck_fork`,
// or the row the operator came about, `questionTalk.js`; `<book>:<row id>` both), and the row's title (and, for a task that asks, the question), conclusion, recommendation, candidates and due are read from the rows the Deck screen already holds, else from the
// book. Pure over the mark and the row, so the band can be drawn before the claude of the tab has said anything. Used by `useQuestionBrief.js` and `QuestionBand.jsx`.

const MARK = /^(.+):(\d+)$/

const clean = (text) => (typeof text === 'string' ? text.trim() : '')

/** The book and the row a mark (`<book>:<row id>`) names, null for none. */
export function parseRowMark(mark) {
  const found = typeof mark === 'string' ? MARK.exec(mark) : null
  return found ? { book: found[1], id: Number(found[2]) } : null
}

/** The lines of a row the band shows, empty ones left out. `item` is a row as the backend sends it. */
export function briefOf(item) {
  const candidates = (Array.isArray(item.candidates) ? item.candidates : []).map(clean).filter(Boolean).join(' / ')
  const day = item.question_due || item.due
  const due = [day ? `due ${day}` : '', item.deadline ? `⚑ ${item.deadline}` : ''].filter(Boolean).join(' ')
  // a task that asks holds the question in its wait condition (its title is the task's own); a request made for the operator is titled with it
  const question = item.level === 'task' ? clean(item.wait_condition) : ''
  return { title: clean(item.title), question, conclusion: clean(item.conclusion), recommendation: clean(item.recommendation), candidates, due }
}
