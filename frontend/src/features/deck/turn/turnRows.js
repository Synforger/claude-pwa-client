// The rows of "your turn" as the table puts them: each thing that waits for the operator (a question to answer, a thing to do, a row answered, a row someone else finished that they asked for, a proposal, a card of changes)
// becomes a row of the table with the facts the headings and the orders read (where it belongs, its state, its day, who holds it, the tab that asks, when it began to wait), and the rows go under the headings the face stacks
// in the order it stacks (the headings are the task table's: table/groupTree.js). What a row is made of is turnSources.js. No screen, no request.

import { tierOfRow } from '../turnSplit.js'
import { groupRows, headingIds } from '../table/groupTree.js'
import { holderKeyOf } from '../table/tableRows.js'
import { sortTurnRows } from './turnSort.js'

export const QUESTION_ROW = 'question'
export const DO_ROW = 'do'
export const ANSWERED_ROW = 'answered'
export const NEWS_ROW = 'news'
export const PROPOSAL_ROW = 'proposal'
export const CHANGED_ROW = 'changed'

const isClosedState = (state) => state === 'done' || state === 'cancelled'

/**
 * One thing that waits, as the table holds it.
 * @param {{ kind: string, key: string, entry: { item: object, path: object[], order_key?: unknown[], waiting_since?: string | null, milestones?: object[] }, payload?: object, places?: object, tier?: object | null, tie?: number[] }} source
 *   `entry` is what the backend sent (for a look, the row and its way), `payload` the line of a look, the proposal or the card itself; `places` and `tier` are given where the row is not one row of a book (a proposal, a card),
 *   `tie` where rows that the order leaves level have their own order (turnSources.js)
 * @param {{ placesOf: Function }} resolver where a row belongs
 * @param {Record<string, object>} tabs the tabs by id
 */
export function turnRowOf(source, resolver, tabs) {
  const { entry } = source
  const { item } = entry
  const tier = source.tier ?? tierOfRow(item, tabs, entry.path)
  // a look names the tab that closed the row; the rest the tab that asks (a row of another machine has none here)
  const tab = source.kind === NEWS_ROW ? tabs[source.payload.writer_id] || null : item.machine ? null : tabs[item.counterpart_tab] || null
  const day = item.deadline || item.question_due || item.due || null
  return {
    key: source.key,
    turnKind: source.kind,
    entry,
    payload: source.payload ?? null,
    tab,
    // the row as the headings read it: the day the answer is due stands where the row's own day does
    item: { ...item, due: item.question_due || item.due || null },
    tier,
    holder: holderKeyOf(item, tier),
    state: item.state,
    labels: Array.isArray(item.labels) ? item.labels : [],
    places: source.places ?? resolver.placesOf(entry),
    handKey: '',
    progress: null,
    dueDay: isClosedState(item.state) ? null : day,
    tieKey: source.tie ?? null,
    rankKey: Array.isArray(entry.order_key) ? entry.order_key : null,
    waitingSince: (typeof entry.waiting_since === 'string' && entry.waiting_since) || item.created_at || null,
    tabName: tab?.title || '',
  }
}

/**
 * The rows under the headings, in the order asked.
 * @param {{ sources: object[], resolver: { placesOf: Function, chainOf: Function, keyOf: Function }, tabs: Record<string, object>, groups: string[], sort: { column: string, direction: string }[], today: string | null, root?: string }} input
 * @returns {{ nodes: object[], headingIds: string[], count: number }}
 */
export function buildTurnNodes({ sources, resolver, tabs, groups, sort, today, root = 'h' }) {
  const rows = sources.map((source) => turnRowOf(source, resolver, tabs))
  const arrange = (list) => sortTurnRows(list, sort)
  const lineIdOf = (row) => `turn:${row.key}`
  const lineOf = (row) => ({ type: 'line', id: lineIdOf(row), row, requests: [] })
  const nodes = groupRows(rows, groups, { arrange, lineOf, today, headsNoDay: false, labelSplit: false, rowKind: 'turn', chainOf: resolver.chainOf, keyOf: resolver.keyOf, lineIdOf, root })
  return { nodes, headingIds: headingIds(nodes), count: rows.length }
}
