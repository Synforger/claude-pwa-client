// The rows of the table under the headings the face stacks: a heading for each value of the first kind of heading, the rows of each under the headings of the next, and so on. A theme or a milestone heading
// nests (the heading of a theme in a theme stands inside its parent's), a row with two places (two themes, two labels) is a full line under each of them, every line carrying how many places the row has
// (`places`), so the screen can mark it; the row is one, so what is written to it shows in every line. A row with no value stands under no heading (a heading of "no theme" would be read as a theme of that name): a row tied to no milestone stands after the headings of the milestones, and a row
// tied to no PJ (a task put straight in a theme or a milestone) as a line among the lines of its heading, after the PJ headings; so a row with no theme, no holder or no state stands after the headings, and so does a row with no day in "your turn" (`headsNoDay`). The one heading of "none"
// left is the label's, the small heading of the tasks of a PJ that carry no label. Inside a heading the headings under it stand before the rows (or after them, as the face chooses). No screen, no request.

import { holderOf } from '../holderLabel.js'
import { compareTiers } from '../tierId.js'
import { dueBandOf, DUE_BANDS } from './dueBand.js'
import { MILESTONE, PROJECT, TASK, THEME } from './rowRelations.js'
import { STATE_ORDER } from './tableSort.js'

const NONE_KEY = '~none'
const KIND_GROUPS = new Set([THEME, MILESTONE, PROJECT])
const NEST_GROUPS = new Set([THEME, MILESTONE])
const LATE_DAY = '9999-12-31'

/**
 * @typedef {{ type: 'heading', id: string, group: string, value: unknown, sample: object | null, row: object | null, count: number, nodes: Node[] }} Heading
 * @typedef {{ type: 'line', id: string, row: object, requests: object[], places: number }} Line
 * `places` is how many lines the row has in the whole tree (1 for a row in one place); a row in more has the heading's id in front of its line's id, so no two lines share one
 * @typedef {Heading | Line} Node
 */

const idKeyOf = (item) => String(item.id)
const rowLineId = (row) => `row:${row.item.id}`

/** The values a row has under a kind of heading, each `{ key, value, sample }`; one with no value is `NONE_KEY`. `keyOf` names a row of a kind a heading stands for (a screen with rows of several books tells two rows of one number apart). */
function valuesOf(row, group, { today, keyOf, headsNoDay = true }) {
  const some = (list) => (list.length > 0 ? list : [{ key: NONE_KEY, value: null }])
  if (KIND_GROUPS.has(group)) return some(row.places[group].map((item) => ({ key: keyOf(item), value: item })))
  if (group === 'assignee') return [{ key: holderOf(row.item, row.tier) ? row.holder : NONE_KEY, value: row.tier, sample: row }]
  if (group === 'state') return [{ key: row.state ?? NONE_KEY, value: row.state }]
  if (group === 'due') {
    const band = dueBandOf(row.item, today)
    return band === 'none' && !headsNoDay ? [{ key: NONE_KEY, value: null }] : [{ key: band, value: band }]
  }
  return some(row.labels.map((label) => ({ key: label, value: label })))
}

const byPlace = (a, b) => a.position - b.position || a.id - b.id
const byDay = (a, b) => (a.due || LATE_DAY).localeCompare(b.due || LATE_DAY) || a.id - b.id

const isOpenRow = (row) => row.item.state !== 'done' && row.item.state !== 'cancelled'
const openCountOf = (heading) => heading.rows.filter(isOpenRow).length

/** The comparison of two headings of a kind: the empty one is always last. */
function headingOrder(group, labelOrder) {
  const inside = {
    [THEME]: (a, b) => byPlace(a.value, b.value),
    [PROJECT]: (a, b) => byPlace(a.value, b.value),
    [MILESTONE]: (a, b) => byDay(a.value, b.value),
    assignee: (a, b) => (a.value && b.value ? compareTiers(a.value, b.value) : a.value ? -1 : b.value ? 1 : a.sample.holder < b.sample.holder ? -1 : a.sample.holder > b.sample.holder ? 1 : 0),
    state: (a, b) => STATE_ORDER.indexOf(a.value) - STATE_ORDER.indexOf(b.value),
    due: (a, b) => DUE_BANDS.indexOf(a.value) - DUE_BANDS.indexOf(b.value),
    label: (a, b) => (labelOrder === 'open' ? openCountOf(b) - openCountOf(a) : 0) || a.value.localeCompare(b.value),
  }[group]
  return (a, b) => (a.key === NONE_KEY) - (b.key === NONE_KEY) || (a.key === NONE_KEY ? 0 : inside(a, b))
}

/**
 * @param {object[]} rows the rows to put under headings (rows of the table)
 * @param {string[]} groups the kinds of heading, the first one outermost
 * @param {{ arrange: (rows: object[]) => object[], lineOf: (row: object) => Line, today: string | null, headsNoDay?: boolean, labelSplit: boolean, rowKind: string, chainOf: (item: object) => object[], headingRowOf?: (item: object) => object, insideOrder?: string, labelOrder?: string, keyOf?: (item: object) => string, lineIdOf?: (row: object) => string, root?: string, isBelowPage?: (value: unknown) => boolean }} context
 *   `headsNoDay` is false where a row with no day stands under no heading of the band of due days ("your turn"), `arrange` puts rows in the order of the table, `lineOf` makes the line of a row (with its requests), `chainOf` is the way up through the rows of a heading's own kind, `keyOf` names a row a heading stands for (its number by default), `headingRowOf` makes the row of the table a heading of a kind of row stands for (its cells), `insideOrder` is `headings` or `rows` (what stands first inside a heading: the headings under it, or the rows tied to it directly), `labelOrder` is `name` or `open` (the headings of labels by name, or the one with the most open rows first), `lineIdOf` is the id of a row's line, `root` is the start of every heading's id (two tables on one screen keep their folds apart), `isBelowPage` says whether the row a heading would stand for lies under the row a page stands in (a heading of a value that is not a row is always below): on a page only the rows below its row are headings, and a row whose only places are the page's row, the rows above it or the rows beside it stands without a heading, after the headings, or before them when the rows come first
 * @returns {Node[]}
 */
export function groupRows(rows, groups, context) {
  const root = context.root ?? 'h'
  const nodes = build(rows, groups, { keyOf: idKeyOf, lineIdOf: rowLineId, insideOrder: 'headings', labelOrder: 'name', ...context, allGroups: groups }, root)
  return countPlaces(nodes, root)
}

function build(rows, groups, context, path) {
  if (groups.length === 0) return context.arrange(rows).map(context.lineOf)
  const [group, ...rest] = groups
  const headings = new Map()
  const tops = []
  const direct = []
  const headingFor = (chain) => {
    let list = tops
    let parentPath = path
    let found = null
    for (const step of chain) {
      const id = `${parentPath}>${group}:${step.key}`
      found = headings.get(id)
      if (!found) {
        found = { id, key: step.key, value: step.value, sample: step.sample ?? null, row: step.value && KIND_GROUPS.has(group) ? context.headingRowOf?.(step.value) ?? null : null, rows: [], below: [] }
        headings.set(id, found)
        list.push(found)
      }
      list = found.below
      parentPath = id
    }
    return found
  }
  for (const row of rows) {
    const values = valuesOf(row, group, context)
    // the places that stand under a heading (on a page, only the rows below the page's row are headings); a row with none of them stands among the lines of the heading it is in
    const placed = values
      .map((place) => {
        const whole = NEST_GROUPS.has(group) && place.value ? [...context.chainOf(place.value).map((item) => ({ key: context.keyOf(item), value: item })), place] : [place]
        return context.isBelowPage ? whole.filter((step) => context.isBelowPage(step.value)) : whole
      })
      .filter((chain) => chain.length > 0)
    if (placed.length === 0) {
      direct.push(row)
      continue
    }
    for (const chain of placed) headingFor(chain).rows.push(row)
  }
  const headed = finish(tops, group, rest, context)
  const tied = direct.length > 0 ? build(direct, rest, context, `${path}>direct`) : []
  return context.insideOrder === 'rows' ? [...tied, ...headed] : [...headed, ...tied]
}

/** The headings made, each as a node with its own lines first, then the headings nested in it. */
function finish(headings, group, rest, context) {
  const order = headingOrder(group, context.labelOrder)
  return [...headings].sort(order).map((heading) => {
    const cut = group === PROJECT && context.labelSplit && context.rowKind === TASK && !context.allGroups.includes('label') && heading.rows.some((row) => row.labels.length > 0)
    const inside = build(heading.rows, cut ? ['label', ...rest] : rest, context, heading.id)
    const nested = finish(heading.below, group, rest, context)
    // the lines of the rows the table lists come before the lines of the tasks that belong to no PJ (a table of PJs with them)
    const isLoose = (node) => node.type !== 'heading' && node.row.kind !== context.rowKind
    const own = [...inside.filter((node) => !isLoose(node)), ...inside.filter(isLoose)]
    const nodes = context.insideOrder === 'rows' ? [...own, ...nested] : [...nested, ...own]
    // a row with no value is a line among the lines after the headings, not a heading of "none" (a heading of "no milestone" would be read as a milestone of that name); the label's is the one small heading kept
    if (group !== 'label' && heading.key === NONE_KEY) return nodes
    return [{ type: 'heading', id: heading.id, group, value: heading.value, sample: heading.sample, row: heading.row, count: countLines(nodes), nodes }]
  }).flat()
}

/** The rows under a heading, each counted once whatever the number of places it stands in below the heading (a PJ in a theme and in the theme inside it is one PJ of the theme's). */
const rowsUnder = (nodes) => new Set(nodes.flatMap((node) => (node.type === 'heading' ? [...rowsUnder(node.nodes)] : [node.row])))
const countLines = (nodes) => rowsUnder(nodes).size

/** Give each line how many lines its row has in the tree, and the heading's id in front of the id of each line of a row that has more than one (the lines of one row must not share an id). */
function countPlaces(nodes, root) {
  const linesOf = new Map()
  const collect = (list) => {
    for (const node of list) {
      if (node.type === 'heading') collect(node.nodes)
      else linesOf.set(node.row, (linesOf.get(node.row) ?? 0) + 1)
    }
  }
  collect(nodes)
  const mark = (list, parentId) => {
    for (const node of list) {
      if (node.type === 'heading') {
        mark(node.nodes, node.id)
        continue
      }
      node.places = linesOf.get(node.row)
      if (node.places > 1) node.id = `${parentId}~${node.id}`
    }
  }
  mark(nodes, root)
  return nodes
}

/** Every heading id in the nodes (what "open all" and a jump walk over). */
export function headingIds(nodes) {
  return nodes.flatMap((node) => (node.type === 'heading' ? [node.id, ...headingIds(node.nodes)] : []))
}
