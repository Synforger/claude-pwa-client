// A book's rows as the one tree the tree view draws: goals, their projects, the tasks of each project and the subtasks of each task, in the
// hand's order, each row once (from a row downwards when the page is that row's). A tier narrows the tree to the rows it holds and the rows above them (the way, drawn faint). No screen,
// no request.

import { DEFAULT_OPEN_LEVELS, childrenByParent, isClosed, isHiddenProvisional, isOpen } from './boardData.js'
import { isMilestone } from './milestoneData.js'
import { rowMatcher } from './rowScope.js'
import { tierResolver } from './tierId.js'

export const ROOT = 'root'

/**
 * @typedef {object} ListNode
 * @property {import('./boardData.js').Item} item
 * @property {string} parent the id of the row above, or `ROOT` for a goal and for a row whose parent is not among the rows
 * @property {import('./tierId.js').Tier | null} tier the tier the row stands in (its own, else that of the row above)
 * @property {boolean} isWay the row stands only for the way to the rows of the tier the list is narrowed to
 * @property {boolean} open the children are drawn under the row
 * @property {{ done: number, cancelled: number }} hiddenClosed how many done and cancelled rows just under the row the tree leaves out (for the note under its rows)
 * @property {number} proposalCount for a goal that holds no confirmed row, only provisional ones the list leaves out: how many of them (else 0)
 * @property {ListNode[]} children every child that is shown, drawn or folded
 */

/** The ids of the rows `matches` (or every row when it is null) and of the rows above them. */
export function keptIds(items, matches) {
  if (!matches) return null
  const byId = new Map(items.map((item) => [item.id, item]))
  const kept = new Set()
  for (const item of items) {
    if (!matches(item)) continue
    for (let row = item; row && !kept.has(row.id); row = byId.get(row.parent_id)) kept.add(row.id)
  }
  return kept
}

/**
 * How many provisional rows a goal holds when it shows nothing else: a goal whose rows are all still proposals looks empty while the list leaves them
 * out. Zero when it shows a confirmed row of the chosen tier (a confirmed row below a provisional one is held by the proposal), or holds no
 * provisional row of the tier, or when the list shows the provisional rows. A row of another tier is only the way to the rows under it, so the
 * walk goes on under it; a done or cancelled row the list leaves out is left out here too, with the rows under it.
 */
function proposalCountOf(goal, groups, { matches, closedHidden, showProvisional }) {
  if (showProvisional) return 0
  let provisional = 0
  const walk = (parentId, underProposal) => {
    for (const row of groups.get(parentId) || []) {
      if (closedHidden(row)) continue
      const proposed = underProposal || row.state === 'provisional'
      const inTier = !matches || matches(row)
      if (inTier && !proposed) return true
      if (inTier && row.state === 'provisional') provisional += 1
      if (walk(row.id, proposed)) return true
    }
    return false
  }
  return walk(goal.id, false) ? 0 : provisional
}

/**
 * @param {import('./boardData.js').Item[]} items every row of one book
 * @param {{ scope: import('./tierId.js').Tier | null, showClosed: boolean, showCancelled?: boolean, closedAtFoot?: boolean, rootId?: number | null, showProvisional?: boolean, pressed: Map<string, boolean>, openLevels?: Record<string, boolean> }} view `scope` is
 *   the tier the tree is narrowed to (null for every row); done rows are left out unless `showClosed`, cancelled rows unless `showCancelled` (as `showClosed` says when it is not given), the rows
 *   under them with them, and provisional rows unless `showProvisional`; `closedAtFoot` puts the done and cancelled rows after the others of their parent; `rootId` draws the rows under that row
 *   only (null for the goals); a row not pressed is open as `openLevels` says of its kind
 * @returns {ListNode[]} the goals (the rows under `rootId`)
 */
export function listTree(items, { scope, showClosed, showCancelled = showClosed, closedAtFoot = false, rootId = null, showProvisional = false, pressed, openLevels = DEFAULT_OPEN_LEVELS }) {
  const groups = childrenByParent(items)
  const tierOf = tierResolver(items)
  const matches = rowMatcher(scope, tierOf)
  const kept = keptIds(items, matches)
  const closedHidden = (item) => (item.state === 'done' ? !showClosed : item.state === 'cancelled' ? !showCancelled : false)
  // A milestone is on an axis of its own (milestoneData.js): it is no root of this tree.
  const shown = (item) => !isMilestone(item) && !closedHidden(item) && !isHiddenProvisional(item, showProvisional) && (!kept || kept.has(item.id))
  const footed = (rows) => (closedAtFoot ? [...rows.filter((item) => !isClosed(item)), ...rows.filter(isClosed)] : rows)
  // the done and cancelled rows just under a row that the tree leaves out (a row that the tier leaves out is not counted)
  const hiddenClosedUnder = (parentId) => {
    const left = (groups.get(parentId) || []).filter((child) => !isMilestone(child) && closedHidden(child) && (!kept || kept.has(child.id)))
    return { done: left.filter((child) => child.state === 'done').length, cancelled: left.filter((child) => child.state === 'cancelled').length }
  }
  const grow = (parentId) => footed((groups.get(parentId) || []).filter(shown)).map((item) => {
    const tier = tierOf(item)
    return {
      item,
      parent: parentId === null ? ROOT : String(parentId),
      tier,
      isWay: !!matches && !matches(item),
      open: isOpen(item, pressed, openLevels),
      hiddenClosed: hiddenClosedUnder(item.id),
      proposalCount: item.level === 'goal' ? proposalCountOf(item, groups, { matches, closedHidden, showProvisional }) : 0,
      children: grow(item.id),
    }
  })
  return grow(rootId)
}

/** The rows that stand on the screen under one parent, from the top: the brothers a drag lands among. */
export function brothersInView(nodes, parent) {
  const found = []
  const walk = (list) => {
    for (const node of list) {
      if (node.parent === parent) found.push(node)
      if (node.open) walk(node.children)
    }
  }
  walk(nodes)
  return found
}
