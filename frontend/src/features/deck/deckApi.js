// The doors of the operator's side of Deck (`/deck/operator/*`) the screen calls: read "your turn", answer a row, confirm a
// provisional one. A failure is thrown as `DeckApiError` (the backend's code and a sentence for the operator).
// The tab doors (`/deck/*`) are not used here: the guard closes the operator's doors to the tabs, and the screen is the only caller.

import { apiFetch } from '../../_common/api.js'
import { translateHttpErrorDetail } from '../../_common/httpError.js'

/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorYourTurnResponse} YourTurnResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorAnswerResponse} AnswerResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorConfirmResponse} ConfirmResponse */

export class DeckApiError extends Error {
  constructor(code, message, status) {
    super(message || code)
    this.code = code
    this.status = status
  }
}

async function call(path, options = {}) {
  let response
  try {
    response = await apiFetch(path, options)
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new DeckApiError('network', '', 0)
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = body?.detail
    const code = detail && typeof detail === 'object' && typeof detail.code === 'string' ? detail.code : `http_${response.status}`
    throw new DeckApiError(code, translateHttpErrorDetail(detail, `HTTP ${response.status}`), response.status)
  }
  return body
}

const postJson = (body) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

/**
 * What waits for the operator, in the books named (all books when `books` is null).
 * @param {string[] | null} books
 * @param {AbortSignal} [signal]
 * @returns {Promise<YourTurnResponse>}
 */
export function fetchYourTurn(books, signal) {
  const query = books ? `?book=${encodeURIComponent(books.join(','))}` : ''
  return call(`/deck/operator/your-turn${query}`, { signal })
}

/**
 * Answer a row with a word, or with the row's own recommendation.
 * @param {{ book: string, id: number, text?: string, recommend?: boolean }} answer
 * @returns {Promise<AnswerResponse>}
 */
export function postAnswer({ book, id, text, recommend }) {
  return call('/deck/operator/answer', postJson(recommend ? { book, item_id: id, recommend: true } : { book, item_id: id, text }))
}

/**
 * Take a provisional row out of "provisional" (it moves to todo).
 * @returns {Promise<ConfirmResponse>}
 */
export function postConfirm({ book, id }) {
  return call('/deck/operator/confirm', postJson({ book, item_id: id }))
}
