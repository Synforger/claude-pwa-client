// What a goal, a project, a task shows besides its own fields, worked out from every row of the book: how many of the rows below it
// are done, the estimate and the actual added up from the leaves, what holds a task back, and what a task's subtasks ask of the
// operator. The sums are the ones of `backend/deck/rules/totals.py`, so the screen and `tabs deck totals` say the same. No screen, no request.

import { childrenByParent, isClosed } from './boardData.js'
import { holderOf } from './holderLabel.js'
import { tierResolver } from './tierId.js'

const OPERATOR = 'operator'
const ESTIMATE_FIELDS = ['estimate_head_pct', 'estimate_children_pct', 'estimate_hours']
const ACTUAL_FIELDS = ['actual_head_pct', 'actual_children_pct', 'actual_hours']

/** @typedef {{ groups: Map<number | null, import('./boardData.js').Item[]>, byId: Map<number, import('./boardData.js').Item>, links: object[], tierOf: (item: object) => import('./tierId.js').Tier | null }} BookFacts */

/** The lookups every figure below is worked out from, made once for a book as it is read. */
export function bookFacts(book) {
  return { groups: childrenByParent(book.items), byId: new Map(book.items.map((item) => [item.id, item])), links: book.links || [], tierOf: tierResolver(book.items) }
}

/** The numbers under `item` that `names` hold, from the lowest rows that hold a value (a row with estimated subtasks counts as them, not twice); null when none is held. */
function leafSum(item, groups, names) {
  const below = (groups.get(item.id) || []).map((child) => leafSum(child, groups, names)).filter(Boolean)
  if (below.length > 0) return below.reduce((sum, part) => sum.map((value, at) => value + part[at]))
  const values = names.map((name) => item[name])
  return values.every((value) => value === null || value === undefined) ? null : values.map((value) => value || 0)
}

const toFigures = (sum) => (sum ? { pct: sum[0] + sum[1], hours: sum[2] } : null)

/** @returns {{ estimate: { pct: number, hours: number } | null, actual: { pct: number, hours: number } | null }} */
export function totalsOf(item, { groups }) {
  return { estimate: toFigures(leafSum(item, groups, ESTIMATE_FIELDS)), actual: toFigures(leafSum(item, groups, ACTUAL_FIELDS)) }
}

/** How many rows of `level` under `item` are done out of all of them (cancelled rows are not counted). */
export function progressOf(item, { groups }, level) {
  let done = 0
  let total = 0
  const walk = (parentId) => {
    for (const child of groups.get(parentId) || []) {
      if (child.level === level && child.state !== 'cancelled') {
        total += 1
        if (child.state === 'done') done += 1
      }
      walk(child.id)
    }
  }
  walk(item.id)
  return { done, total }
}

/**
 * What holds a row back: the rows it depends on that are not closed (with who holds each: the operator, a person or a tier), the books it waits for (named,
 * nothing of what they hold) and, while it is waiting, what it waits for.
 * @returns {({ kind: 'row', title: string, holder: ReturnType<typeof holderOf> } | { kind: 'book', book: string } | { kind: 'wait', text: string })[]}
 */
export function blockersOf(item, { byId, links, tierOf }) {
  const held = []
  for (const link of links) {
    if (link.kind !== 'depends' || link.item_id !== item.id) continue
    const other = byId.get(link.other_id)
    if (other && !isClosed(other)) held.push({ kind: 'row', title: other.title, holder: holderOf(other, tierOf(other)) })
    else if (!other && link.external_db) held.push({ kind: 'book', book: link.external_db })
  }
  const waiting = item.state === 'waiting' ? [item.wait_condition, item.waiting_on].filter(Boolean).join(' / ') : ''
  return waiting ? [...held, { kind: 'wait', text: waiting }] : held
}

/** The subtasks the operator has to answer among `children` (nodes of the list): how many, and the title of the first. */
export function questionsOf(children) {
  const asked = children.filter(({ item }) => item.assignee === OPERATOR && !isClosed(item) && item.state !== 'provisional')
  return { count: asked.length, first: asked[0]?.item.title ?? null }
}
