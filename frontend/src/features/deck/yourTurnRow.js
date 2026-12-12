// What one row of "your turn" shows, worked out from the entry the backend sent: the way from the goal, the answers
// that can be given with a button, the due mark. A pure function, so the screen only draws it.

/** The ` › ` that stands between the steps of the way. */
export const PATH_SEPARATOR = ' › '

// The marks of the backend (contract: `marks` of a row) that colour the due day (a due or a deadline that is close is `soon`).
const OVERDUE_MARKS = ['overdue', 'due_passed']
const SOON_MARKS = ['date_soon', 'deadline_soon']

const clean = (text) => (typeof text === 'string' ? text.trim() : '')

/** `late` when the day is past, `soon` when it is within the days the backend counts as soon, else null. */
export function dueMarkOf(marks) {
  if (!Array.isArray(marks)) return null
  if (marks.some((mark) => OVERDUE_MARKS.includes(mark))) return 'late'
  return marks.some((mark) => SOON_MARKS.includes(mark)) ? 'soon' : null
}

/**
 * The buttons that answer a row, in the order of its candidates. The one that is the recommendation is marked. When
 * the recommendation is not among the candidates it stands first as a button of its own, which is answered as the row's
 * recommendation (`recommend`), not as a typed word.
 * @returns {{ label: string, recommended: boolean, recommend: boolean }[]}
 */
export function answerChoicesOf(item) {
  const recommendation = clean(item.recommendation)
  const candidates = (Array.isArray(item.candidates) ? item.candidates : []).map(clean).filter(Boolean)
  const choices = candidates.map((label) => ({ label, recommended: label === recommendation, recommend: false }))
  if (recommendation && !candidates.includes(recommendation)) {
    choices.unshift({ label: recommendation, recommended: true, recommend: true })
  }
  return choices
}

/**
 * @param {import('./yourTurnData.js').Entry} entry
 * @returns the lines of a row
 */
export function rowOf(entry) {
  const { item, path } = entry
  return {
    key: `${item.book}:${item.id}`,
    book: item.book,
    id: item.id,
    state: item.state,
    // The way from the goal down to (not including) the subtask, and the subtask's own title apart: the screen draws the
    // title large and the way small above it.
    way: path.map((step) => step.title),
    title: item.title,
    conclusion: clean(item.conclusion),
    recommendation: clean(item.recommendation),
    choices: answerChoicesOf(item),
    due: item.due || null,
    dueMark: dueMarkOf(item.marks),
    counterpart: item.counterpart_tab || null,
    answer: clean(item.answer),
  }
}
