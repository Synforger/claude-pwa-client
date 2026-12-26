// The doors of the operator's side of Deck (`/deck/operator/*`) the screen calls: read "your turn", answer a row, confirm a
// provisional one, decide a proposal whole or one entry of it, take a proposal back, open the tab of a row, read the rows and the 7-day outlook and the calendar, read the record of a row, put the rows under a parent in a new order, read and keep the named views of this machine. A failure is thrown as `DeckApiError` (the backend's code and a sentence for the operator).
// The tab doors (`/deck/*`) are not used here: the guard closes the operator's doors to the tabs, and the screen is the only caller.

import { apiFetch } from '../../_common/api.js'
import { translateHttpErrorDetail } from '../../_common/httpError.js'

/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorYourTurnResponse} YourTurnResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorAnswerResponse} AnswerResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorConfirmResponse} ConfirmResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorProposalsBookProposalDecideResponse} DecideResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorProposalsBookProposalWithdrawResponse} WithdrawResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorChangesResponse} ChangesResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorChangesSeenResponse} SeenResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorItemsResponse} ItemsResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorTabsTabOpenResponse} OpenTabResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorItemsBookItemConversationResponse} RowConversationResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorProposalsBookProposalConversationResponse} ProposalConversationResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorOutlookResponse} OutlookResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorItemsBookReorderResponse} ReorderResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PostDeckOperatorItemsBookItemStateResponse} StateResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').PatchDeckOperatorItemsBookItemResponse} ChangeResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorItemsBookItemRecordResponse} RecordResponse */
/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorViewPresetsResponse} PresetsResponse */

// The backend asks Google for every calendar, so the calendar gets longer than the usual request.
const CALENDAR_TIMEOUT_MS = 20_000
// The doors of "to the conversation" answer as soon as the tab is decided (a tier tab may have to be placed first),
// and the claude of the tab starts in the background. The usual 10 seconds cut a press off while the backend went on: the screen said it could not connect
// and the press came to nothing, so these wait longer.
const OPEN_TIMEOUT_MS = 30_000
// A decision carried to the other machine waits for that machine to write it (the backend gives it up after 30 seconds).
const PEER_DECIDE_TIMEOUT_MS = 40_000

export class DeckApiError extends Error {
  /**
   * @param {string[]} [codes] what the backend's `deck_refused` lists (`dependency_open:7`, `missing_field:actual_hours`), empty for any other error
   * @param {Record<string, string[]>} [rows] for each of those codes the rows it is about (`personal#21 項目 1`: the book, the row and the entry of a bundle), empty when it names none
   * @param {Record<string, unknown>} [params] the rest of what the backend says about the failure (the machine that did not answer, whether the call left)
   */
  constructor(code, message, status, codes = [], rows = {}, params = {}) {
    super(message || code)
    this.code = code
    this.status = status
    this.codes = codes
    this.rows = rows
    this.params = params
  }
}

/** The one call of every door below; `pages/pageApi.js` and `sheetSend.js` call their doors with it too. */
export async function call(path, options = {}) {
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
    const codes = Array.isArray(detail?.params?.codes) ? detail.params.codes : []
    const rows = detail?.params?.rows && typeof detail.params.rows === 'object' ? detail.params.rows : {}
    const params = detail?.params && typeof detail.params === 'object' ? detail.params : {}
    throw new DeckApiError(code, translateHttpErrorDetail(detail, `HTTP ${response.status}`), response.status, codes, rows, params)
  }
  return body
}

export const postJson = (body) => ({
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
 * Open the tab of a row so that the screen can move to its conversation: a tab asleep, or with no claude running, is started in its own
 * conversation in the background (the answer comes at once; the tab is `waking` in the overview until it takes input); one that runs is left.
 * A tab that is gone is `DeckApiError('deck_tab_gone')`.
 * @param {string} tab
 * @returns {Promise<OpenTabResponse>}
 */
export function postOpenTab(tab) {
  return call(`/deck/operator/tabs/${encodeURIComponent(tab)}/open`, { ...postJson({}), timeoutMs: OPEN_TIMEOUT_MS })
}

/**
 * Open the conversation of a row: the tab that asked the question (the tab of the tier that holds the row when that tab is gone: `taken_over` for an open row that
 * tab took over), answered at once while its claude starts in the background. No fork is made. A row nobody holds is `DeckApiError('deck_no_conversation')`.
 * @param {{ book: string, id: number }} row
 * @returns {Promise<RowConversationResponse>}
 */
export function postOpenRowConversation({ book, id }) {
  return call(`/deck/operator/items/${encodeURIComponent(book)}/${encodeURIComponent(id)}/conversation`, { ...postJson({}), timeoutMs: OPEN_TIMEOUT_MS })
}

/**
 * Open the conversation of a proposal: the tab that put it forward (a sleeping one is started in the background, the answer comes at once). No fork is made
 * for a proposal and no other tab is given it: one whose tab is gone is `DeckApiError('deck_tab_gone')` (the screen shows no "Talk ›" for it).
 * @param {{ book: string, proposal: number }} bundle
 * @returns {Promise<ProposalConversationResponse>}
 */
export function postOpenProposalConversation({ book, proposal }) {
  return call(`/deck/operator/proposals/${encodeURIComponent(book)}/${proposal}/conversation`, { ...postJson({}), timeoutMs: OPEN_TIMEOUT_MS })
}

/**
 * Take a proposal back as the operator (the button in the head of its card): its provisional rows are cancelled and its recorded changes dropped. `note` is the
 * sentence written with it (left out when empty): the tab that put the proposal forward is told it with the notice.
 * @param {{ book: string, proposal: number, note?: string }} bundle
 * @returns {Promise<WithdrawResponse>}
 */
export function postWithdrawProposal({ book, proposal, note }) {
  return call(`/deck/operator/proposals/${encodeURIComponent(book)}/${proposal}/withdraw`, postJson(note ? { note } : {}))
}

/**
 * Take a provisional row out of "provisional" (it moves to todo).
 * @returns {Promise<ConfirmResponse>}
 */
export function postConfirm({ book, id }) {
  return call('/deck/operator/confirm', postJson({ book, item_id: id }))
}

/**
 * Decide a whole proposal by what it recommends: its rows are made firm and its changes written, or none is. `note` is the sentence written with it
 * (left out when empty): a line of the record of each row, and told to the tab that put the proposal forward.
 * @param {{ book: string, proposal: number, note?: string }} bundle
 * @returns {Promise<DecideResponse>}
 */
export function postDecideProposal({ book, proposal, note }) {
  return call(`/deck/operator/proposals/${encodeURIComponent(book)}/${proposal}/decide`, postJson(note ? { note } : {}))
}

/**
 * Decide one entry of a proposal: a row put forward is made firm, or a change is written.
 * @param {{ book: string, proposal: number, entry: number, note?: string }} entry
 * @returns {Promise<DecideResponse>}
 */
export function postConfirmEntry({ book, proposal, entry, note }) {
  return call(`/deck/operator/proposals/${encodeURIComponent(book)}/${proposal}/entries/${entry}/confirm`, postJson(note ? { note } : {}))
}

/**
 * The operator's decision of a proposal (or of a row of no proposal) of the other machine `machine`: carried there by this machine's backend and written in that machine's book
 * (`kind`: `decide` the whole proposal, `entry` one entry of it, `withdraw` take it back, `confirm` a row of no proposal). A machine that does not answer is the failure
 * `deck_peer_no_answer` (`params.machine`, `params.sent`: whether the call left) and nothing is written; what that machine refuses comes back as its own refusal does.
 * @param {{ machine: string, kind: 'decide' | 'entry' | 'withdraw' | 'confirm', book: string, proposal?: number | null, entry?: number | null, item?: number | null, note?: string }} decision
 * @returns {Promise<DecideResponse>}
 */
export function postDecideOnPeer({ machine, kind, book, proposal = null, entry = null, item = null, note }) {
  return call(`/deck/operator/peers/${encodeURIComponent(machine)}/decide`, { ...postJson({ kind, book, proposal, entry, item, ...(note ? { note } : {}) }), timeoutMs: PEER_DECIDE_TIMEOUT_MS })
}

/**
 * The changes the tabs wrote that the operator has not looked at, newest first (lines of the record marked for review).
 * @param {AbortSignal} [signal]
 * @returns {Promise<ChangesResponse>}
 */
export function fetchChanges(signal) {
  return call('/deck/operator/changes', { signal })
}

/**
 * Mark changes as looked at (they leave the column), the lines `eventIds` of one book. `decision` is `reverted` when the operator put the changes back first, and `note` the sentence they wrote
 * with it (kept in the record of each row and told to the tab that wrote the changes); `label` is what the card is called in that notice.
 * @param {{ book: string, eventIds: number[], decision?: 'seen' | 'reverted', note?: string, label?: string }} seen
 * @returns {Promise<SeenResponse>}
 */
export function postSeenChanges({ book, eventIds, decision, note, label }) {
  return call('/deck/operator/changes/seen', postJson({ book, event_ids: eventIds, ...(decision ? { decision } : {}), ...(note ? { note } : {}), ...(label ? { label } : {}) }))
}

/**
 * Every row of the books named (all books when `books` is null), with the lines between rows and the advice on health.
 * @param {string[] | null} books
 * @param {AbortSignal} [signal]
 * @returns {Promise<ItemsResponse>}
 */
export function fetchItems(books, signal) {
  const query = books ? `?book=${encodeURIComponent(books.join(','))}` : ''
  return call(`/deck/operator/items${query}`, { signal })
}

/**
 * Each account's 7-day window: when it resets, what is planned in it, what it has cost and what is left.
 * @param {AbortSignal} [signal]
 * @returns {Promise<OutlookResponse>}
 */
export function fetchOutlook(signal) {
  return call('/deck/operator/outlook', { signal })
}

/**
 * The events of the calendars of every book between two times, merged. A book that cannot be read leaves the others be: its line in `books` carries
 * the code (`calendar_not_configured` for a book with no calendar, `calendar_unreachable` for one that was never read).
 * @param {{ start: Date, end: Date }} range
 * @param {AbortSignal} [signal]
 * @returns {Promise<{ events: Array<{ id: string, book: string, color: string | null, title: string, start: string, end: string, all_day: boolean }>, unread_calendars: number, books: Array<{ book: string, unread_calendars: number, error: string | null }> }>}
 */
export function fetchCalendar({ start, end }, signal) {
  const query = new URLSearchParams({ from: start.toISOString(), to: end.toISOString() })
  return call(`/deck/operator/calendar?${query}`, { signal, timeoutMs: CALENDAR_TIMEOUT_MS, retry: 0, cache: 'no-store' })
}

/**
 * Put the rows under a parent (null for the goals) in a new order; `ids` are exactly its children.
 * @param {{ book: string, parentId: number | null, ids: number[] }} order
 * @returns {Promise<ReorderResponse>}
 */
export function postReorder({ book, parentId, ids }) {
  return call(`/deck/operator/items/${encodeURIComponent(book)}/reorder`, postJson({ parent_id: parentId, ids }))
}

/**
 * Move a row to a state, as the operator. A refusal is `DeckApiError('deck_refused')` whose `codes` say what is missing or what holds the row.
 * @param {{ book: string, id: number, to: string, evidence?: string, reason?: string }} move
 * @returns {Promise<StateResponse>}
 */
export function postState({ book, id, to, evidence, reason }) {
  return call(`/deck/operator/items/${encodeURIComponent(book)}/${id}/state`, postJson({ to, ...(evidence ? { evidence } : {}), ...(reason ? { reason } : {}) }))
}

/**
 * Pass a row in review (`verdict` `pass`) or send it back with a reason (`fix`), as the operator.
 * @param {{ book: string, id: number, verdict: 'pass' | 'fix', reason?: string }} answer
 * @returns {Promise<StateResponse>}
 */
export function postReview({ book, id, verdict, reason }) {
  return call(`/deck/operator/items/${encodeURIComponent(book)}/${id}/review`, postJson({ verdict, ...(reason ? { reason } : {}) }))
}

/**
 * Change fields of a row, as the operator.
 * @param {{ book: string, id: number, changes: Record<string, unknown> }} change
 * @returns {Promise<ChangeResponse>}
 */
export function patchItem({ book, id, changes }) {
  return call(`/deck/operator/items/${encodeURIComponent(book)}/${id}`, { ...postJson({ changes }), method: 'PATCH' })
}

/**
 * The lines of the record of a row, oldest first.
 * @param {{ book: string, id: number }} row
 * @param {AbortSignal} [signal]
 * @returns {Promise<RecordResponse>}
 */
export function fetchRecord({ book, id }, signal) {
  return call(`/deck/operator/items/${encodeURIComponent(book)}/${id}/record`, { signal })
}

/**
 * The named views of this machine's screen and the one each screen opens with; `available` is false on a machine that keeps none.
 * @param {AbortSignal} [signal]
 * @returns {Promise<PresetsResponse>}
 */
export function fetchViewPresets(signal) {
  return call('/deck/operator/view-presets', { signal })
}

/**
 * Keep the presets and the defaults in place of what was kept before (the whole of them).
 * @param {{ presets: { name: string, screen: string, view: object }[], defaults: Record<string, string> }} body
 * @returns {Promise<PresetsResponse>}
 */
export function putViewPresets(body) {
  return call('/deck/operator/view-presets', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
}
