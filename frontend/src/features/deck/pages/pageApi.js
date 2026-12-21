// The doors a page reads that the backend gives Deck's derived reading through: the timeline of a goal, a project or a milestone, and the questions the operator was asked under a row with what they answered.
// A failure is thrown as `DeckApiError`. Used by `useFeed.js`, `PageQuestions.jsx` and `SheetQuestions.jsx`.

import { call } from '../deckApi.js'

const path = (kind, { book, id }) => `/deck/operator/items/${encodeURIComponent(book)}/${encodeURIComponent(id)}/${kind}`

/** The lines of the body, whether the door answers the list itself or an object that holds it under `key`. */
const listOf = (body, key) => (Array.isArray(body) ? body : Array.isArray(body?.[key]) ? body[key] : [])

/**
 * What was done, decided and answered under a row, newest first.
 * @param {{ book: string, id: number }} row
 * @param {AbortSignal} [signal]
 * @returns {Promise<{ at: string, kind: 'done' | 'decided' | 'answered', item_id: number, title: string, line: string, refs: string[] }[]>}
 */
export async function fetchTimeline(row, signal) {
  return listOf(await call(path('timeline', row), { signal }), 'entries')
}

/** @typedef {{ id: number, item_id: number, title: string, since_last: string | null, now_state: string | null, outcomes: string[], candidates: string[], recommendation: string | null, conclusion: string | null,
 *   question_due: string | null, needs_human: boolean, asked_by: string | null, asked_at: string, answer: string | null, answered_by: string | null, answered_at: string | null }} Question */

/**
 * Every question put to the operator on a row, newest first, each with its answer once there is one.
 * @param {{ book: string, id: number }} row
 * @param {AbortSignal} [signal]
 * @returns {Promise<Question[]>}
 */
export async function fetchQuestions(row, signal) {
  return listOf(await call(path('questions', row), { signal }), 'questions')
}

/**
 * The questions of several rows of a book together, newest first (a page and a sheet read the rows under them this way, as the door gives a row's own).
 * @param {{ book: string, id: number }[]} rows
 * @param {AbortSignal} [signal]
 * @returns {Promise<Question[]>}
 */
export async function fetchQuestionsOf(rows, signal) {
  const found = (await Promise.all(rows.map((row) => fetchQuestions(row, signal)))).flat()
  return [...new Map(found.map((question) => [question.id, question])).values()].sort((a, b) => (b.answered_at ?? b.asked_at).localeCompare(a.answered_at ?? a.asked_at))
}
