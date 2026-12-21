// The rows of a book in the hand's order, the folds, and the steps of putting a row in a new place among its brothers. No screen and no network here.
//
// The shape is the one of `GET /deck/operator/items` (contracts/_generated/http-endpoints.ts): each book has `items`, every row of
// it, with `parent_id` and `position` (the place among the rows of the same parent). The hand's order is that position, so the
// list shows the brothers by it and nothing else.

/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorItemsResponse['books'][number]} Book */
/** @typedef {Book['items'][number]} Item */

const CLOSED_STATES = new Set(['done', 'cancelled'])
// What is open at first, by the kind of row: a goal and a project show their children, a task folds its subtasks until it is pressed. The bar's
// "Display" menu keeps the operator's own choice (displayState.js) in this shape.
export const DEFAULT_OPEN_LEVELS = Object.freeze({ goal: true, project: true, task: false })

export const isClosed = (item) => CLOSED_STATES.has(item.state)

/** Whether a row is a standing goal (the one that holds the daily errands: it has a `permanent_key` and never ends). */
export const isStanding = (item) => item.level === 'goal' && !!item.permanent_key

/** Whether a row is left out for being provisional (put forward by a tab, not decided yet) while the bar does not ask for those. */
export const isHiddenProvisional = (item, showProvisional) => !showProvisional && item.state === 'provisional'

export const rowKey = (item) => `${item.book}:${item.id}`


// The standing goal stands after the others, as the backend puts it last in the one order of what to do (rules/hand_position.py).
const byPositionThenId = (a, b) => Number(isStanding(a)) - Number(isStanding(b)) || a.position - b.position || a.id - b.id

/** The rows grouped by their parent (`null` for the goals, for a row whose parent is not among the rows, and for a project under a milestone: a milestone is on an axis of its
 *  own and holds no row of the tree), each group in the hand's order, the standing goal last of the goals. */
export function childrenByParent(items) {
  const levelOf = new Map(items.map((item) => [item.id, item.level]))
  const groups = new Map()
  for (const item of items) {
    const parent = item.parent_id !== null && levelOf.has(item.parent_id) && levelOf.get(item.parent_id) !== 'milestone' ? item.parent_id : null
    if (!groups.has(parent)) groups.set(parent, [])
    groups.get(parent).push(item)
  }
  for (const group of groups.values()) group.sort(byPositionThenId)
  return groups
}

/** The key of a fold in `pressed`. */
export const foldKey = (item) => rowKey(item)

/** Whether the children of `item` are shown: what the operator pressed, else what `openLevels` says of its kind (a subtask has no children to show). */
export const isOpen = (item, pressed, openLevels = DEFAULT_OPEN_LEVELS) => (pressed.has(foldKey(item)) ? pressed.get(foldKey(item)) : openLevels[item.level] === true)

/** The ids of every child of `parentId` (hidden ones too, as the backend wants exactly the children), in the hand's order. */
export function siblingIds(items, parentId) {
  const known = new Set(items.map((item) => item.id))
  const parent = items.find((item) => item.id === parentId)
  if (parent?.level === 'milestone') return items.filter((item) => item.parent_id === parentId).sort(byPositionThenId).map((item) => item.id)
  return (childrenByParent(items).get(parentId !== null && known.has(parentId) ? parentId : null) || []).map((item) => item.id)
}

/** `ids` with `id` taken out and put just before `beforeId` (at the end when `beforeId` is null). */
export function moveBefore(ids, id, beforeId) {
  const rest = ids.filter((other) => other !== id)
  const at = beforeId === null ? rest.length : rest.indexOf(beforeId)
  if (at < 0) return ids
  return [...rest.slice(0, at), id, ...rest.slice(at)]
}

/** Where a row dragged to the height `y` lands among the brothers whose middles are `middles` (from the top): the number of middles above `y`. */
export function dropIndex(middles, y) {
  return middles.filter((middle) => middle < y).length
}

/**
 * The full order of the children after the drag: the dragged row goes before the visible brother at `index` of `visibleIds` (the
 * brothers that stand on the screen without the dragged row), or after the last of them. A brother that is hidden keeps its place
 * beside the visible one it followed.
 * @returns {number[] | null} the new order of every child, or null when the row stays where it was
 */
export function orderAfterDrag(allIds, visibleIds, id, index) {
  // Let go where it stood among the brothers that are on the screen: nothing moves, whatever hidden brothers lie between them.
  if (visibleIds.indexOf(id) === index) return null
  const others = visibleIds.filter((other) => other !== id)
  const beforeId = index >= others.length ? null : others[index]
  const next = beforeId === null && others.length > 0
    ? afterBrother(allIds, id, others[others.length - 1])
    : moveBefore(allIds, id, beforeId)
  return next.every((value, at) => value === allIds[at]) ? null : next
}

function afterBrother(allIds, id, lastId) {
  const rest = allIds.filter((other) => other !== id)
  const at = rest.indexOf(lastId)
  return [...rest.slice(0, at + 1), id, ...rest.slice(at + 1)]
}

/** The rows with new places: `reordered` is what the backend answers (the children of one parent, with the new `position`). */
export function applyOrder(items, reordered) {
  const placed = new Map(reordered.map((item) => [item.id, item]))
  return items.map((item) => placed.get(item.id) || item)
}

/** The titles of the rows above `item`, the goal first. */
export function wayOf(item, byId) {
  const way = []
  for (let parent = byId.get(item.parent_id); parent; parent = byId.get(parent.parent_id)) way.unshift(parent.title)
  return way
}
