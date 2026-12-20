// The sentences at the top of the drawer of a row of "your turn" that say what the row asks and why: who asked, from where in the work, the conclusion, the
// recommendation, the candidates, the days, why it is asked and the words it was asked in. Every part comes from the row (nothing is kept apart from it), and a part the
// row has no value for leaves its sentence out, so the operator who opens a row reads what the question is without going to its conversation. Pure over the row
// (`yourTurnRow.js`) and the words (`t`). Used by `RowSummary.jsx`.

import { PATH_SEPARATOR } from './yourTurnRow.js'
import { tierLabel } from './tierId.js'

/** The sentence that says who asks what, and from where in the work (the goal down to the task the question is under; a task that asks is named itself). */
function askLine(row, t) {
  const who = row.tier ? tierLabel(row.tier, { withAgent: false, machine: row.machine || null }) : ''
  const where = row.way.map((step) => step.title).filter(Boolean).join(PATH_SEPARATOR)
  const onTask = row.level === 'task' && row.question
  const key = `deck.turn_sum_${onTask ? 'task_ask' : 'ask'}${who ? '_who' : ''}${where ? '_where' : ''}`
  return t(key, { who, where, title: row.title, question: row.question })
}

/** The recommendation, the candidates and the days as sentences of one line, none for what the row does not hold. */
function offerLine(row, t) {
  const days = [row.due, row.deadline && `⚑ ${row.deadline}`].filter(Boolean).join(' ')
  // A question with a form says its recommendation and candidates above (`RowForm.jsx`)
  return [
    !row.hasForm && row.recommendation && t('deck.turn_sum_recommendation', { text: row.recommendation }),
    !row.hasForm && row.candidates.length > 0 && t('deck.turn_sum_candidates', { text: row.candidates.join(' / ') }),
    days && t('deck.turn_sum_days', { text: days }),
  ].filter(Boolean).join(' ')
}

/**
 * @param {object} row a row as `rowOf` works it out
 * @param {Function} t the words
 * @returns {{ name: string, text: string }[]} the lines in the order they are read, `name` being the part of the row it comes from
 */
export function summaryLines(row, t) {
  return [
    { name: 'ask', text: askLine(row, t) },
    { name: 'conclusion', text: !row.hasForm && row.conclusion && t('deck.turn_sum_conclusion', { text: row.conclusion }) },
    { name: 'offer', text: offerLine(row, t) },
    { name: 'why', text: row.why && t('deck.turn_sum_why', { text: row.why }) },
    { name: 'request', text: row.requestText && t('deck.turn_sum_request', { text: row.requestText }) },
  ].filter((line) => line.text)
}
