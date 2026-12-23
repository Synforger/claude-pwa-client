// The changes a tab already wrote that the operator has not looked at (`GET /deck/operator/changes`: lines of the record marked for review), put
// into the cards of the "changed" column: one card for each tab and day (the books are not told apart), each row once with what was changed in it, and
// the steps that put a row back. Pure: no screen, no request. Used by ChangedCard.jsx, ChangedEntry.jsx and turn/turnSources.js.

/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorChangesResponse['changes'][number]} ChangeLine */

// A line is a `ChangeLine` (`{book, event_id, item_id, at, writer_id, kind, payload, item}`); `kind` is `created`, `fields_changed` (`payload` is `{field: {from, to}}`),
// `state_changed` (`{from, to, reason?}`) or `reordered` (`{from, to}`, the places among the brothers).

import { todayText } from './yourTurnRow.js'

/** The kinds of line that are a change a row can show. */
const KINDS = new Set(['created', 'fields_changed', 'state_changed', 'reordered'])

/** The day of a line on this device (`2026-12-13T17:00:00+00:00` is `2026-12-14` in Japan): the time moved to the device's own zone, then its date, as the backend's
 *  `local_day` does for the count of the band. Empty when the text is no time. */
export const dayOf = (at) => {
  const moment = new Date(at)
  return typeof at === 'string' && !Number.isNaN(moment.getTime()) ? todayText(moment) : ''
}

/** The key of a card in the picture: the tab that wrote and the day (the books are not told apart: the count of the band counts the same pairs). */
export const cardKey = (card) => `${card.tab}:${card.day}`

const readable = (line) => !!line && typeof line.book === 'string' && Number.isInteger(line.event_id) && !!line.item && KINDS.has(line.kind)

const isChange = (value) => !!value && typeof value === 'object' && 'to' in value

function fieldsOf(payload) {
  return Object.entries(payload || {}).filter(([, value]) => isChange(value)).map(([field, value]) => ({ field, from: value.from ?? null, to: value.to ?? null }))
}

function entryFor(card, line) {
  let entry = card.entries.find((found) => found.book === line.book && found.itemId === line.item_id)
  if (!entry) {
    entry = { key: `${cardKey(card)}:${line.book}:${line.item_id}`, book: line.book, itemId: line.item_id, item: line.item, added: false, diffs: [], cancel: null, cancelFrom: null, order: null, eventIds: [], stateEventIds: [] }
    card.entries.push(entry)
  }
  entry.eventIds.push(line.event_id)
  return entry
}

function fold(entry, line) {
  const { kind, payload = {} } = line
  if (kind === 'created') entry.added = true
  if (kind === 'fields_changed') entry.diffs.push(...fieldsOf(payload))
  if (kind === 'reordered') entry.order = { from: payload.from ?? null, to: payload.to ?? null }
  if (kind === 'state_changed') {
    if (payload.to === 'cancelled') {
      entry.cancel = typeof payload.reason === 'string' ? payload.reason : ''
      entry.cancelFrom = payload.from ?? null
    } else {
      entry.diffs.push({ field: 'state', from: payload.from ?? null, to: payload.to ?? null })
      entry.stateEventIds.push(line.event_id)
    }
  }
}

/**
 * @param {ChangeLine[]} lines the lines the backend gave, newest first
 * @returns {{ tab: string, alive: boolean, day: string, at: string, entries: object[], lines: { book: string, eventId: number }[] }[]} the cards, the newest day first, `at` the time of the newest line of the card; the lines of a row
 *   the tab wrote in one day are one entry (oldest line first, so a row changed twice shows the first old value and the last new one is the later line)
 */
export function cardsOf(lines) {
  const cards = []
  for (const line of [...(Array.isArray(lines) ? lines : [])].filter(readable).reverse()) {
    const [tab, day] = [line.writer_id, dayOf(line.at)]
    let card = cards.find((found) => found.tab === tab && found.day === day)
    if (!card) {
      // whether the tab is still there is the backend's word (`writer_alive`), the screen only reads it
      card = { tab, alive: line.writer_alive === true, day, entries: [], lines: [] }
      cards.push(card)
    }
    // the lines are read oldest first here, so the last one read is the newest write of the card
    card.at = line.at
    card.lines.push({ book: line.book, eventId: line.event_id })
    fold(entryFor(card, line), line)
  }
  return cards.reverse()
}

/** How many cards the lines make (the number the switch and the band show for this column). */
export const cardCount = (lines) => cardsOf(lines).length

/** The ids of the lines of a card for each book (`{book: [id, ...]}`): the ids are those of the book's own record, so `seen` is sent for one book at a time. */
export function idsByBook(lines) {
  const byBook = {}
  for (const { book, eventId } of lines) (byBook[book] ||= []).push(eventId)
  return byBook
}

/**
 * What puts an entry back, in the order it is done: `patch` (the old values of the fields), `state` (a cancelled row back to todo, the one move out of cancelled), `cancel`
 * (a row that was made is cancelled, as the way back from a row that was made) and `order` (the place among the brothers before).
 * @returns {{ op: 'patch', changes: object } | { op: 'state', to: string } | { op: 'cancel' } | { op: 'order', from: number }}[]
 */
export function revertPlan(entry) {
  const steps = []
  const fields = entry.diffs.filter((diff) => diff.field !== 'state')
  if (fields.length > 0) steps.push({ op: 'patch', changes: Object.fromEntries(fields.map((diff) => [diff.field, diff.from])) })
  // Out of cancelled a row can only go to todo (the table of moves), whatever state it was cancelled from.
  if (entry.cancel !== null && entry.cancelFrom) steps.push({ op: 'state', to: 'todo' })
  else if (entry.added) steps.push({ op: 'cancel' })
  if (entry.order && Number.isInteger(entry.order.from)) steps.push({ op: 'order', from: entry.order.from })
  return steps
}

/** The lines of an entry that putting it back settles: all of them but the ones that moved its state (a state moves only by the table of moves, which has no way back to the state before, so those lines stay to be seen). */
export const revertedEventIds = (entry) => entry.eventIds.filter((eventId) => !entry.stateEventIds.includes(eventId))

/** Whether there is a way back for the entry (a change that a plan cannot undo has no "put back"). */
export const canRevert = (entry) => revertPlan(entry).length > 0

/**
 * The ids of the brothers of a row in the order that puts it back at the place `from` (counted from 0 among them).
 * @param {{ id: number, parent_id: number | null, position: number }[]} items every row of the book
 * @param {{ id: number, parent_id: number | null }} item the row that was moved
 * @param {number} from the place it had
 */
export function brothersWithRowAt(items, item, from) {
  const brothers = items.filter((row) => (row.parent_id ?? null) === (item.parent_id ?? null)).sort((a, b) => a.position - b.position || a.id - b.id).map((row) => row.id)
  const others = brothers.filter((id) => id !== item.id)
  others.splice(Math.max(0, Math.min(from, others.length)), 0, item.id)
  return others
}
