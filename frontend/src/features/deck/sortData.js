// How the screens of Deck put rows in order and under headings, in one place: the tree (the kanban and the gantt draw the brothers of each parent by it) and the proposals call these same functions.
// A screen turns what it has (a row of a book, a bundle of a tab) into a record of the fields the orders and the headings read (`itemRecord`, `bundleRecord`), asks for the order (`sortRecords`)
// and the headings (`groupRecords`), and draws what comes back. The orders of the tree (`siblingOrder`) put the brothers of each parent in the order, so that an order of the tree holds only
// among brothers; the proposals put the whole in it. What each screen offers (`ORDERS`, `GROUPS`) and what it starts with (`DEFAULT_CHOICE`) is also here. The task table and "your turn" have their
// own orders and headings (table/tableSort.js, turn/turnSort.js). No screen, no request.

import { childrenByParent } from './boardData.js'
import { compareTiers } from './tierId.js'

export const LIST = 'list'
export const PROPOSALS = 'proposals'

export const DUE = 'due'
export const RANK = 'rank'
export const HAND = 'hand'
export const WAITING = 'waiting'
export const CREATED_NEW = 'created_new'
export const CREATED_OLD = 'created_old'
export const MOVED_NEW = 'moved_new'
export const MOVED_OLD = 'moved_old'
export const HEAVY = 'heavy'
export const COUNT = 'count'

export const NONE = 'none'
export const TIER = 'tier'

/** The orders each screen offers, in the order they are listed: only those that mean something there (the heavy order is the tree's, the count of entries the proposals'). */
export const ORDERS = {
  [LIST]: [DUE, RANK, HAND, CREATED_NEW, CREATED_OLD, MOVED_NEW, MOVED_OLD, HEAVY],
  [PROPOSALS]: [WAITING, CREATED_NEW, CREATED_OLD, COUNT],
}

/** The headings each screen offers. The tree stands under its goals and has none; the proposals have no day, no state of a row and no milestone to be grouped by. */
export const GROUPS = {
  [LIST]: [NONE],
  [PROPOSALS]: [NONE, TIER],
}

/** What each surface starts with: the tree holds the order of what to do first and the proposals who has waited longest. */
export const DEFAULT_CHOICE = Object.freeze({
  list_tree: Object.freeze({ order: RANK, group: NONE }),
  proposals: Object.freeze({ order: WAITING, group: NONE }),
})

const CLOSED = new Set(['done', 'cancelled'])

const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0)

/** The three estimates added into the share of the 7-day window a row is expected to take (null when none is written). */
function heavyOf(item) {
  const head = item.estimate_head_pct ?? null
  const children = item.estimate_children_pct ?? null
  return head === null && children === null ? null : (head ?? 0) + (children ?? 0)
}

/**
 * The record of a row of a book.
 * @param {object} item a row as the backend gives it
 * @param {object} [extra] `tier` (a tier of tierId.js), and any field of the record to override
 */
export function itemRecord(item, extra = {}) {
  return {
    ref: item, key: `${item.machine || ''}:${item.book}:${item.id}`, state: item.state, due: item.question_due || item.due || null, deadline: item.deadline || null,
    rank: item.rank ?? null, position: item.position ?? 0, created_at: item.created_at || '', updated_at: item.updated_at || '',
    heavy: heavyOf(item), count: 0, blocked: false, tier: null, ...extra,
  }
}

/** The record of a bundle of proposals: how long it has waited (`created_at`), how many entries it holds, and whether one of them is refused now. */
export const bundleRecord = (bundle, tier = null) => ({
  ref: bundle, key: `${bundle.machine || ''}:${bundle.book}:${bundle.id ?? ''}`, state: 'provisional', due: null, deadline: null, rank: null, position: 0, created_at: bundle.created_at || '',
  updated_at: '', heavy: null, count: Array.isArray(bundle.entries) ? bundle.entries.length : 0, blocked: !!bundle.blocked, tier,
})

const dayOf = (record) => record.deadline || record.due

/** Where a record stands among the days: 0 past, 1 today, 2 coming, 3 no day, 4 a row that is done or cancelled (it has no day to come). */
export function dueClass(record, today) {
  if (CLOSED.has(record.state)) return 4
  const day = dayOf(record)
  if (!day) return 3
  return day < today ? 0 : day === today ? 1 : 2
}

const nullsLast = (read, direction) => (a, b) => {
  const left = read(a)
  const right = read(b)
  if (left === null || left === undefined || left === '') return right === null || right === undefined || right === '' ? 0 : 1
  if (right === null || right === undefined || right === '') return -1
  return direction * compare(left, right)
}
const byRank = nullsLast((record) => record.rank, 1)
const byHand = (a, b) => a.position - b.position
// a bundle with an entry the rules refuse now waits for its tab to mend it, so it stands after the others
const blockedLast = (a, b) => Number(a.blocked) - Number(b.blocked)

/** The comparison of the records of an order: the order's own key first, then the order of what to do, the hand's place and the row's name, so that no two orders leave a tie open. */
export function comparatorFor(order, today) {
  const keys = {
    [DUE]: (a, b) => dueClass(a, today) - dueClass(b, today) || (dueClass(a, today) < 3 ? compare(dayOf(a), dayOf(b)) : 0),
    [RANK]: byRank,
    [HAND]: byHand,
    [WAITING]: (a, b) => blockedLast(a, b) || nullsLast((record) => record.created_at, 1)(a, b),
    [CREATED_NEW]: nullsLast((record) => record.created_at, -1),
    [CREATED_OLD]: nullsLast((record) => record.created_at, 1),
    [MOVED_NEW]: nullsLast((record) => record.updated_at, -1),
    [MOVED_OLD]: nullsLast((record) => record.updated_at, 1),
    [HEAVY]: nullsLast((record) => record.heavy, -1),
    [COUNT]: (a, b) => blockedLast(a, b) || b.count - a.count,
  }
  const first = keys[order] || byHand
  return (a, b) => first(a, b) || byRank(a, b) || byHand(a, b) || compare(a.key, b.key)
}

/** The records in the order `order` asks for (a copy). */
export const sortRecords = (records, order, today) => [...records].sort(comparatorFor(order, today))

/**
 * The records under headings, each heading's records in the order they came in (so sort first). `none` is one group with no heading; a group with no record is not given.
 * @returns {{ id: string, kind: string, value: unknown, records: object[] }[]} `value` is the tier; null for the group of records that have none
 */
export function groupRecords(records, group) {
  if (group === TIER) return tierGroups(records)
  return [{ id: 'all', kind: NONE, value: null, records }]
}

function tierGroups(records) {
  const by = new Map()
  for (const record of records) {
    const id = record.tier?.id ?? ''
    if (!by.has(id)) by.set(id, { id: `tier:${id}`, kind: TIER, value: record.tier ?? null, records: [] })
    by.get(id).records.push(record)
  }
  // the tree's order of tiers; the rows of no tier stand last
  return [...by.entries()].sort(([a, left], [b, right]) => (a === '' ? 1 : b === '' ? -1 : compareTiers(left.value, right.value))).map(([, found]) => found)
}

/**
 * The rows of a book with the brothers of each parent put in the order `order` asks for (their `position` is written again): the tree draws the brothers by `position`, so an order
 * of the tree holds among brothers. The hand's order is the places the rows have.
 * @param {object[]} items every row of one book
 */
export function siblingOrder(items, order, today) {
  if (order === HAND) return items
  const place = new Map()
  for (const group of childrenByParent(items).values()) {
    sortRecords(group.map((item) => itemRecord(item)), order, today).forEach((record, at) => place.set(record.ref.id, at))
  }
  return items.map((item) => ({ ...item, position: place.get(item.id) ?? item.position }))
}

/** `choice` held to what a screen offers: an order or a heading it does not have (an older value, another screen's) becomes the screen's own start. */
export function validChoice(screen, surface, choice) {
  const start = DEFAULT_CHOICE[surface]
  const order = choice && ORDERS[screen].includes(choice.order) ? choice.order : start.order
  const group = choice && GROUPS[screen].includes(choice.group) ? choice.group : start.group
  return { order, group }
}
