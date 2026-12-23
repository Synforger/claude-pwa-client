// How the tree of Deck (the kanban and the gantt draw the brothers of each parent by it) puts rows in order, in one place.
// A row of a book is turned into a record of the fields the orders read (`itemRecord`), the order is asked for (`sortRecords`), and `siblingOrder` puts the brothers of each parent in it, so that an order holds only
// among brothers. What the tree offers (`ORDERS`) and what it starts with (`DEFAULT_CHOICE`) is also here. The task table and "your turn" have their own orders and headings (table/tableSort.js, turn/turnSort.js).
// No screen, no request.

import { childrenByParent } from './boardData.js'

export const LIST = 'list'

export const DUE = 'due'
export const RANK = 'rank'
export const HAND = 'hand'
export const CREATED_NEW = 'created_new'
export const CREATED_OLD = 'created_old'
export const MOVED_NEW = 'moved_new'
export const MOVED_OLD = 'moved_old'
export const HEAVY = 'heavy'

/** The orders the tree offers, in the order they are listed. */
export const ORDERS = { [LIST]: [DUE, RANK, HAND, CREATED_NEW, CREATED_OLD, MOVED_NEW, MOVED_OLD, HEAVY] }

/** What each surface starts with: the tree holds the order of what to do first. */
export const DEFAULT_CHOICE = Object.freeze({ list_tree: Object.freeze({ order: RANK }) })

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
 * @param {object} [extra] any field of the record to override
 */
export function itemRecord(item, extra = {}) {
  return {
    ref: item, key: `${item.machine || ''}:${item.book}:${item.id}`, state: item.state, due: item.question_due || item.due || null, deadline: item.deadline || null,
    rank: item.rank ?? null, position: item.position ?? 0, created_at: item.created_at || '', updated_at: item.updated_at || '',
    heavy: heavyOf(item), ...extra,
  }
}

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

/** The comparison of the records of an order: the order's own key first, then the order of what to do, the hand's place and the row's name, so that no two orders leave a tie open. */
export function comparatorFor(order, today) {
  const keys = {
    [DUE]: (a, b) => dueClass(a, today) - dueClass(b, today) || (dueClass(a, today) < 3 ? compare(dayOf(a), dayOf(b)) : 0),
    [RANK]: byRank,
    [HAND]: byHand,
    [CREATED_NEW]: nullsLast((record) => record.created_at, -1),
    [CREATED_OLD]: nullsLast((record) => record.created_at, 1),
    [MOVED_NEW]: nullsLast((record) => record.updated_at, -1),
    [MOVED_OLD]: nullsLast((record) => record.updated_at, 1),
    [HEAVY]: nullsLast((record) => record.heavy, -1),
  }
  const first = keys[order] || byHand
  return (a, b) => first(a, b) || byRank(a, b) || byHand(a, b) || compare(a.key, b.key)
}

/** The records in the order `order` asks for (a copy). */
export const sortRecords = (records, order, today) => [...records].sort(comparatorFor(order, today))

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

/** `choice` held to what the tree offers: an order it does not have (an older value) becomes its own start. */
export function validChoice(choice) {
  return { order: choice && ORDERS[LIST].includes(choice.order) ? choice.order : DEFAULT_CHOICE.list_tree.order }
}
