// How the screens of Deck put rows in order and under headings, in one place: the list (the task seat), "your turn" (the questions) and the proposals call these same functions.
// A screen turns what it has (a row of a book, an entry of "your turn", a bundle of a tab) into a record of the fields the orders and the headings read (`itemRecord`,
// `turnRecord`, `bundleRecord`), asks for the order (`sortRecords`) and the headings (`groupRecords`), and draws what comes back. The orders of the tree (`siblingOrder`)
// put the brothers of each parent in the order, so that an order of the tree holds only among brothers; the flat list and the other two screens put the whole in it.
// What each screen offers (`ORDERS`, `GROUPS`) and what it starts with (`DEFAULT_CHOICE`) is also here. No screen, no request.

import { childrenByParent } from './boardData.js'
import { compareTiers } from './tierId.js'
import { addDays } from './todayData.js'

export const LIST = 'list'
export const TURN = 'turn'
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
export const BAND = 'band'
export const STATE = 'state'
export const TIER = 'tier'
export const MILESTONE = 'milestone'

export const TREE = 'tree'
export const FLAT = 'flat'

/** The orders each screen offers, in the order they are listed: only those that mean something there (the heavy order is the list's, the count of entries the proposals'). */
export const ORDERS = {
  [LIST]: [DUE, RANK, HAND, CREATED_NEW, CREATED_OLD, MOVED_NEW, MOVED_OLD, HEAVY],
  [TURN]: [DUE, RANK, WAITING, CREATED_NEW, CREATED_OLD, MOVED_NEW, MOVED_OLD],
  [PROPOSALS]: [WAITING, CREATED_NEW, CREATED_OLD, COUNT],
}

/** The headings each screen offers. The proposals have no day, no state of a row and no milestone to be grouped by. */
export const GROUPS = {
  [LIST]: [NONE, BAND, STATE, TIER, MILESTONE],
  [TURN]: [NONE, BAND, STATE, TIER, MILESTONE],
  [PROPOSALS]: [NONE, TIER],
}

/** What each surface starts with: the tree of the list holds the order of what to do first, the flat list the nearest day under the bands of days, "your turn" the same, and the proposals who has waited longest. */
export const DEFAULT_CHOICE = Object.freeze({
  list_tree: Object.freeze({ order: RANK, group: NONE }),
  list_flat: Object.freeze({ order: DUE, group: BAND }),
  turn: Object.freeze({ order: DUE, group: BAND }),
  proposals: Object.freeze({ order: WAITING, group: NONE }),
})

/** The bands of days, in the order they are drawn: past, today, within 3 days, the rest of this week, later, no day. */
export const BANDS = ['overdue', 'today', 'soon', 'week', 'later', 'none']
const SOON_DAYS = 3
const STATES = ['doing', 'todo', 'waiting', 'someday', 'provisional', 'done', 'cancelled']
const CLOSED = new Set(['done', 'cancelled'])
const DAY_MS = 86_400_000

const daysBetween = (from, to) => Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / DAY_MS)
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
 * @param {object} [extra] `tier` (a tier of tierId.js), `milestones` (`{id, title, due}` by day), and any field of the record to override
 */
export function itemRecord(item, extra = {}) {
  return {
    ref: item, key: `${item.machine || ''}:${item.book}:${item.id}`, state: item.state, due: item.question_due || item.due || null, deadline: item.deadline || null,
    rank: item.rank ?? null, position: item.position ?? 0, created_at: item.created_at || '', updated_at: item.updated_at || '', waiting_since: null,
    heavy: heavyOf(item), count: 0, blocked: false, tier: null, milestones: [], orderKey: null, ...extra,
  }
}

/** The record of an entry of "your turn": its row, with when it began to wait for the operator, the milestones its project works toward and the key of the one order. */
export const turnRecord = (entry, tier = null) => itemRecord(entry.item, {
  ref: entry, waiting_since: typeof entry.waiting_since === 'string' ? entry.waiting_since : null, orderKey: Array.isArray(entry.order_key) ? entry.order_key : null,
  milestones: Array.isArray(entry.milestones) ? entry.milestones.filter((milestone) => milestone && typeof milestone.title === 'string') : [], tier,
})

/** The record of a bundle of proposals: how long it has waited (`created_at`), how many entries it holds, and whether one of them is refused now. */
export const bundleRecord = (bundle, tier = null) => ({
  ref: bundle, key: `${bundle.machine || ''}:${bundle.book}:${bundle.id ?? ''}`, state: 'provisional', due: null, deadline: null, rank: null, position: 0, created_at: bundle.created_at || '',
  updated_at: '', waiting_since: null, heavy: null, count: Array.isArray(bundle.entries) ? bundle.entries.length : 0, blocked: !!bundle.blocked, tier, milestones: [], orderKey: null,
})

const dayOf = (record) => record.deadline || record.due

/** Where a record stands among the days: 0 past, 1 today, 2 coming, 3 no day, 4 a row that is done or cancelled (it has no day to come). */
export function dueClass(record, today) {
  if (CLOSED.has(record.state)) return 4
  const day = dayOf(record)
  if (!day) return 3
  return day < today ? 0 : day === today ? 1 : 2
}

/** The band of days a record is in: a row with a ⚑ deadline stands by the day of the deadline. */
export function bandOf(record, today) {
  const klass = dueClass(record, today)
  if (klass === 3 || klass === 4) return 'none'
  if (klass === 0) return 'overdue'
  if (klass === 1) return 'today'
  const day = dayOf(record)
  if (daysBetween(today, day) <= SOON_DAYS) return 'soon'
  // the week is Monday to Sunday, as the calendar's: what is left of it after the 3 days
  const weekday = new Date(`${today}T00:00:00Z`).getUTCDay()
  return day <= addDays(today, (7 - weekday) % 7) ? 'week' : 'later'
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
const keyOrder = (a, b) => {
  for (let at = 0; at < Math.min(a.length, b.length); at += 1) if (a[at] !== b[at]) return a[at] < b[at] ? -1 : 1
  return a.length - b.length
}
// a bundle with an entry the rules refuse now waits for its tab to mend it, so it stands after the others
const blockedLast = (a, b) => Number(a.blocked) - Number(b.blocked)
const bySince = (read) => (a, b) => nullsLast((record) => read(record) || null, 1)(a, b)

/** The comparison of the records of an order: the order's own key first, then the order of what to do, the hand's place and the row's name, so that no two orders leave a tie open. */
export function comparatorFor(order, today) {
  const keys = {
    [DUE]: (a, b) => dueClass(a, today) - dueClass(b, today) || (dueClass(a, today) < 3 ? compare(dayOf(a), dayOf(b)) : 0),
    [RANK]: (a, b) => (a.orderKey && b.orderKey ? keyOrder(a.orderKey, b.orderKey) : byRank(a, b)),
    [HAND]: byHand,
    [WAITING]: (a, b) => blockedLast(a, b) || bySince((record) => record.waiting_since || record.created_at)(a, b),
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
 * @returns {{ id: string, kind: string, value: unknown, records: object[] }[]} `value` is the band or the state (a word), the tier, or the milestone (`{id, title, due}`); null for the group of records that have none
 */
export function groupRecords(records, group, today) {
  if (group === BAND) return fixedGroups(records, BANDS, (record) => bandOf(record, today), BAND)
  if (group === STATE) return fixedGroups(records, STATES, (record) => record.state, STATE)
  if (group === TIER) return tierGroups(records)
  if (group === MILESTONE) return milestoneGroups(records)
  return [{ id: 'all', kind: NONE, value: null, records }]
}

function fixedGroups(records, names, read, kind) {
  const by = new Map(names.map((name) => [name, []]))
  for (const record of records) (by.get(read(record)) || by.get(names.at(-1))).push(record)
  return names.filter((name) => by.get(name).length > 0).map((name) => ({ id: `${kind}:${name}`, kind, value: name, records: by.get(name) }))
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

function milestoneGroups(records) {
  const by = new Map()
  for (const record of records) {
    // a row of a project that works toward several milestones stands under the nearest in time
    const first = record.milestones[0] ?? null
    const id = first ? first.id : ''
    if (!by.has(id)) by.set(id, { id: `milestone:${id}`, kind: MILESTONE, value: first, records: [] })
    by.get(id).records.push(record)
  }
  const found = [...by.values()]
  const dayOfGroup = (group) => group.value.due || '9999-12-31'
  return [...found.filter((group) => group.value), ...found.filter((group) => !group.value)].sort((a, b) => (!a.value ? 1 : !b.value ? -1 : compare(dayOfGroup(a), dayOfGroup(b)) || a.value.id - b.value.id))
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
