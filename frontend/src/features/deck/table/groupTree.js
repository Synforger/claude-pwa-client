// The rows of the table under the headings the face stacks: a heading for each value of the first kind of heading, the rows of each under the headings of the next, and so on. A theme or a milestone heading
// nests (the heading of a theme in a theme stands inside its parent's), a row with two places (two themes, two labels) is a full line under the first and a folded line under the others, with how many other
// places it has and where its own is. A row with no value stands under a last heading of its own ("no theme"), but for a milestone: the rows tied to none stand after the headings of the milestones with no heading. No screen, no request.

import { compareTiers } from '../tierId.js'
import { dueBandOf, DUE_BANDS } from './dueBand.js'
import { MILESTONE, PROJECT, TASK, THEME } from './rowRelations.js'
import { STATE_ORDER } from './tableSort.js'

const NONE_KEY = '~none'
const KIND_GROUPS = new Set([THEME, MILESTONE, PROJECT])
const NEST_GROUPS = new Set([THEME, MILESTONE])
const LATE_DAY = '9999-12-31'

/**
 * @typedef {{ type: 'heading', id: string, group: string, value: unknown, sample: object | null, count: number, nodes: Node[] }} Heading
 * @typedef {{ type: 'line', id: string, row: object, requests: object[] }} Line
 * @typedef {{ type: 'folded', id: string, row: object, others: number, homeId: string, homePath: string[] }} Folded
 * @typedef {Heading | Line | Folded} Node
 */

const idKeyOf = (item) => String(item.id)
const rowLineId = (row) => `row:${row.item.id}`

/** The values a row has under a kind of heading, each `{ key, value, sample }`; one with no value is `NONE_KEY`. `keyOf` names a row of a kind a heading stands for (a screen with rows of several books tells two rows of one number apart). */
function valuesOf(row, group, today, keyOf) {
  const some = (list) => (list.length > 0 ? list : [{ key: NONE_KEY, value: null }])
  if (KIND_GROUPS.has(group)) return some(row.places[group].map((item) => ({ key: keyOf(item), value: item })))
  if (group === 'assignee') return [{ key: row.holder, value: row.tier, sample: row }]
  if (group === 'state') return [{ key: row.state ?? NONE_KEY, value: row.state }]
  if (group === 'due') {
    const band = dueBandOf(row.item, today)
    return [{ key: band, value: band }]
  }
  return some(row.labels.map((label) => ({ key: label, value: label })))
}

const byPlace = (a, b) => a.position - b.position || a.id - b.id
const byDay = (a, b) => (a.due || LATE_DAY).localeCompare(b.due || LATE_DAY) || a.id - b.id

/** The comparison of two headings of a kind: the empty one is always last. */
function headingOrder(group) {
  const inside = {
    [THEME]: (a, b) => byPlace(a.value, b.value),
    [PROJECT]: (a, b) => byPlace(a.value, b.value),
    [MILESTONE]: (a, b) => byDay(a.value, b.value),
    assignee: (a, b) => (a.value && b.value ? compareTiers(a.value, b.value) : a.value ? -1 : b.value ? 1 : a.sample.holder < b.sample.holder ? -1 : a.sample.holder > b.sample.holder ? 1 : 0),
    state: (a, b) => STATE_ORDER.indexOf(a.value) - STATE_ORDER.indexOf(b.value),
    due: (a, b) => DUE_BANDS.indexOf(a.value) - DUE_BANDS.indexOf(b.value),
    label: (a, b) => a.value.localeCompare(b.value),
  }[group]
  return (a, b) => (a.key === NONE_KEY) - (b.key === NONE_KEY) || (a.key === NONE_KEY ? 0 : inside(a, b))
}

/**
 * @param {object[]} rows the rows to put under headings (rows of the table)
 * @param {string[]} groups the kinds of heading, the first one outermost
 * @param {{ arrange: (rows: object[]) => object[], lineOf: (row: object) => Line, today: string | null, labelSplit: boolean, rowKind: string, chainOf: (item: object) => object[], keyOf?: (item: object) => string, lineIdOf?: (row: object) => string, root?: string }} context
 *   `arrange` puts rows in the order of the table, `lineOf` makes the line of a row (with its requests), `chainOf` is the way up through the rows of a heading's own kind, `keyOf` names a row a heading stands for (its number by default), `lineIdOf` is the id of a row's line (what a folded line goes to), `root` is the start of every heading's id (two tables on one screen keep their folds apart)
 * @returns {Node[]}
 */
export function groupRows(rows, groups, context) {
  const nodes = build(rows, groups, { keyOf: idKeyOf, lineIdOf: rowLineId, ...context, allGroups: groups }, context.root ?? 'h')
  return annotateHomes(nodes)
}

function build(rows, groups, context, path) {
  if (groups.length === 0) return context.arrange(rows).map(context.lineOf)
  const [group, ...rest] = groups
  const headings = new Map()
  const tops = []
  const headingFor = (chain) => {
    let list = tops
    let parentPath = path
    let found = null
    for (const step of chain) {
      const id = `${parentPath}>${group}:${step.key}`
      found = headings.get(id)
      if (!found) {
        found = { id, key: step.key, value: step.value, sample: step.sample ?? null, rows: [], folded: [], below: [] }
        headings.set(id, found)
        list.push(found)
      }
      list = found.below
      parentPath = id
    }
    return found
  }
  for (const row of rows) {
    const values = valuesOf(row, group, context.today, context.keyOf)
    values.forEach((place, at) => {
      const chain = NEST_GROUPS.has(group) && place.value ? [...context.chainOf(place.value).map((item) => ({ key: context.keyOf(item), value: item })), place] : [place]
      const heading = headingFor(chain)
      if (at === 0) heading.rows.push(row)
      else heading.folded.push({ row, others: values.length - 1 })
    })
  }
  return finish(tops, group, rest, context)
}

/** The headings made, each as a node with its own lines first, then its folded lines, then the headings nested in it. */
function finish(headings, group, rest, context) {
  const order = headingOrder(group)
  return [...headings].sort(order).map((heading) => {
    const cut = group === PROJECT && context.labelSplit && context.rowKind === TASK && !context.allGroups.includes('label') && heading.rows.some((row) => row.labels.length > 0)
    const inside = build(heading.rows, cut ? ['label', ...rest] : rest, context, heading.id)
    const othersOf = new Map(heading.folded.map(({ row, others }) => [row, others]))
    const folded = context.arrange(heading.folded.map(({ row }) => row)).map((row) => ({ type: 'folded', id: `${heading.id}~${context.lineIdOf(row)}`, row, others: othersOf.get(row), homeId: context.lineIdOf(row), homePath: [] }))
    const nested = finish(heading.below, group, rest, context)
    const nodes = [...inside, ...folded, ...nested]
    // the rows tied to no milestone stand after the bands of the milestones with no heading of their own: they are not a milestone
    if (group === MILESTONE && heading.key === NONE_KEY) return nodes
    return [{ type: 'heading', id: heading.id, group, value: heading.value, sample: heading.sample, count: countLines(nodes), nodes }]
  }).flat()
}

/** The lines under a heading, a folded line counted as one (so a heading that holds only folded lines does not read as empty). */
const countLines = (nodes) => nodes.reduce((sum, node) => sum + (node.type === 'heading' ? node.count : 1), 0)

/** Give each folded line the headings above its row's own line, so a press can open them and go there. */
function annotateHomes(nodes) {
  const homes = new Map()
  const walk = (list, path) => {
    for (const node of list) {
      if (node.type === 'line' && !homes.has(node.id)) homes.set(node.id, path)
      else if (node.type === 'heading') walk(node.nodes, [...path, node.id])
    }
  }
  walk(nodes, [])
  const fill = (list) => {
    for (const node of list) {
      if (node.type === 'folded') node.homePath = homes.get(node.homeId) ?? []
      else if (node.type === 'heading') fill(node.nodes)
    }
  }
  fill(nodes)
  return nodes
}

/** Every heading id in the nodes (what "open all" and a jump walk over). */
export function headingIds(nodes) {
  return nodes.flatMap((node) => (node.type === 'heading' ? [node.id, ...headingIds(node.nodes)] : []))
}
