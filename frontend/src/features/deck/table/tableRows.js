// The rows of one page's table, out of one book's rows: which kind of row the page lists (the goals of a book, the projects of a goal, the tasks of a project, the requests of a task; the tasks
// of every goal or project together when the rows are put under headings of them), which of them show (done, cancelled and provisional rows by the face's choices, a tier by the split), each
// row with its facts (the state and progress Deck derives for a goal and a project, the chips of the projects of a goal, where a task stands), the order, the headings and the requests that stand
// under their task. No screen, no request.

import { childrenByParent, isHiddenProvisional } from '../boardData.js'
import { keptIds } from '../listTree.js'
import { isMilestone } from '../milestoneData.js'
import { rowMatcher } from '../rowScope.js'
import { compareTiers, tierResolver } from '../tierId.js'
import { columnsOf } from './tableColumns.js'
import { progressOf, shownStateOf } from './progressOf.js'
import { STATE_ORDER, sortRows } from './tableSort.js'

const LEVEL_UNDER = { goal: 'project', project: 'task', task: 'subtask' }
const OPERATOR = 'operator'
const NO_HOLDER = '~'
const NO_PARENT = Number.MAX_SAFE_INTEGER

const byPlace = (a, b) => a.position - b.position || a.id - b.id
const isClosedRow = (item) => item.state === 'done' || item.state === 'cancelled'
const newerFirst = (a, b) => (a.item.updated_at < b.item.updated_at ? 1 : a.item.updated_at > b.item.updated_at ? -1 : 0)

/** Whether a row shows by the face's choices. */
const showsBy = (item, flags) => !isMilestone(item) && !isHiddenProvisional(item, flags.showProvisional) && (item.state !== 'done' || flags.closedMode !== 'hide') && (item.state !== 'cancelled' || flags.showCancelled)

/** The key the order of the tier column and the headings of tiers read: the tier's id, the operator before it, a person's name, `~` for a row held by nobody. */
function holderKeyOf(item, tier) {
  if (item.assignee === OPERATOR) return ' operator'
  if (item.assignee && !tier) return item.assignee
  return tier ? tier.id : NO_HOLDER
}

/**
 * @param {{ items: import('../boardData.js').Item[], rootId: number | null, group: string, sort: { column: string, direction: string }[], scope: object | null, flags: { closedMode: string, showCancelled: boolean, showProvisional: boolean, showRequests: boolean }, hidden: string[] }} input
 *   `rootId` is the row the page stands in (null for the book), `group` a heading of the face, `scope` the tier the split cuts to, `hidden` the hidden columns
 * @returns {{ level: string, across: boolean, columns: string[], groups: { id: string, kind: string, value: unknown, sample: object | null, lines: { row: object, request: boolean }[] }[], count: number, hiddenCount: { done: number, cancelled: number } }}
 *   `count` is the rows listed (requests apart); `hiddenCount` the done and cancelled rows the face leaves out
 */
export function buildTable({ items, rootId, group, sort, scope, flags, hidden }) {
  const byId = new Map(items.map((item) => [item.id, item]))
  const children = childrenByParent(items)
  const tierOf = tierResolver(items)
  const kept = keptIds(items, rowMatcher(scope, tierOf))
  const rootLevel = rootId === null ? null : byId.get(rootId)?.level ?? null
  const across = (group === 'goal' || group === 'project') && (rootLevel === null || rootLevel === 'goal')
  const level = across ? 'task' : rootLevel === null ? 'goal' : LEVEL_UNDER[rootLevel] || 'subtask'
  const columns = columnsOf(level, { across, hidden })
  const stays = (item) => !kept || kept.has(item.id)

  // the rows of the level, under the rows that show, in the tree's order
  const collect = (ruleFlags) => {
    const found = []
    const walk = (parentId) => {
      for (const item of children.get(parentId) || []) {
        if (!showsBy(item, ruleFlags) || !stays(item)) continue
        if (across ? item.level === 'task' : true) found.push(item)
        if (across) walk(item.id)
      }
    }
    walk(rootId)
    return found
  }
  const listed = collect(flags)
  const everything = collect({ closedMode: 'flow', showCancelled: true, showProvisional: flags.showProvisional })
  const shownIds = new Set(listed.map((item) => item.id))
  const hiddenCount = { done: 0, cancelled: 0 }
  for (const item of everything) {
    if (shownIds.has(item.id)) continue
    if (item.state === 'done') hiddenCount.done += 1
    else if (item.state === 'cancelled') hiddenCount.cancelled += 1
  }

  const ancestor = (item, wanted) => {
    for (let row = byId.get(item.parent_id); row; row = byId.get(row.parent_id)) if (row.level === wanted) return row
    return null
  }
  const rowOf = (item) => {
    const tier = tierOf(item)
    const projects = item.level === 'goal' ? (children.get(item.id) || []).filter((row) => row.level === 'project') : []
    const shownProjects = projects.filter((row) => showsBy(row, flags) && stays(row))
    return {
      item,
      tier,
      holder: holderKeyOf(item, tier),
      state: shownStateOf(item, children),
      progress: progressOf(item, children),
      goal: ancestor(item, 'goal'),
      pj: ancestor(item, 'project'),
      projects: shownProjects,
      projectsHidden: projects.length - shownProjects.length,
    }
  }
  const rows = listed.map(rowOf)
  const requestsOf = (row) => {
    if (!flags.showRequests || row.item.level !== 'task') return []
    const own = (children.get(row.item.id) || []).filter((item) => item.level === 'subtask' && showsBy(item, flags) && stays(item)).map(rowOf)
    return arranged(own)
  }
  const arranged = (list) => {
    const ordered = sortRows(list, sort, columns)
    if (flags.closedMode !== 'bottom') return ordered
    return [...ordered.filter((row) => !isClosedRow(row.item)), ...ordered.filter((row) => isClosedRow(row.item)).sort(newerFirst)]
  }
  const linesOf = (list) => arranged(list).flatMap((row) => [{ row, request: false }, ...requestsOf(row).map((request) => ({ row: request, request: true }))])

  return { level, across, columns, groups: groupLines(rows, group, across, linesOf), count: rows.length, hiddenCount }
}

/** The rows under the headings the face asks for, each heading's lines in the order. A heading of a goal or a project is only for the tasks of several of them (`across`). */
function groupLines(rows, group, across, linesOf) {
  const kind = (group === 'goal' || group === 'project') && !across ? 'none' : group
  if (kind === 'none') return [{ id: 'all', kind, value: null, sample: null, lines: linesOf(rows) }]
  const keyOf = { goal: (row) => row.goal?.id ?? NO_PARENT, project: (row) => row.pj?.id ?? NO_PARENT, tier: (row) => row.holder, state: (row) => row.state }[kind]
  const by = new Map()
  for (const row of rows) {
    const key = keyOf(row)
    if (!by.has(key)) by.set(key, [])
    by.get(key).push(row)
  }
  const entries = [...by.entries()].map(([key, own]) => ({ id: `${kind}:${key}`, kind, value: headOf(kind, own[0]), sample: own[0], lines: linesOf(own) }))
  const order = {
    goal: (a, b) => byPlace(a.value ?? { position: NO_PARENT, id: NO_PARENT }, b.value ?? { position: NO_PARENT, id: NO_PARENT }),
    project: (a, b) => byPlace(a.value ?? { position: NO_PARENT, id: NO_PARENT }, b.value ?? { position: NO_PARENT, id: NO_PARENT }),
    tier: (a, b) => (a.value && b.value ? compareTiers(a.value, b.value) : a.value ? -1 : b.value ? 1 : a.sample.holder < b.sample.holder ? -1 : a.sample.holder > b.sample.holder ? 1 : 0),
    state: (a, b) => STATE_ORDER.indexOf(a.value) - STATE_ORDER.indexOf(b.value),
  }[kind]
  return entries.sort(order)
}

/** What a heading stands for: the goal or the project, the tier (null for a row held by the operator, a person or nobody: the `sample` row says which), or the state. */
function headOf(kind, row) {
  if (kind === 'goal') return row.goal
  if (kind === 'project') return row.pj
  if (kind === 'tier') return row.tier
  return row.state
}
