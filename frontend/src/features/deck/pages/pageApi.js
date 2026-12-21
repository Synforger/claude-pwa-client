// The doors a page reads that the backend gives Deck's derived reading through: the timeline of a goal, a project or a milestone, and the questions the operator was asked under a row with what they answered.
// A failure is thrown as `DeckApiError`. Used by `useFeed.js`.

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

/**
 * The questions asked under a row (the project's page reads them for the project), newest first, each with its answer when it has one.
 * @param {{ book: string, id: number }} row
 * @param {AbortSignal} [signal]
 * @returns {Promise<{ id: number, item_id: number, title: string, answer: string | null, answered_at: string | null, asked_at: string | null, needs_human: boolean }[]>}
 */
export async function fetchQuestions(row, signal) {
  return listOf(await call(path('questions', row), { signal }), 'questions')
}
