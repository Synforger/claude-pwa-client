// The tree of rows the list draws, and the steps of putting a row in a new place among its brothers. No screen and no network here.
//
// The shape is the one of `GET /deck/operator/items` (contracts/_generated/http-endpoints.ts): each book has `items`, every row of
// it, with `parent_id` and `position` (the place among the rows of the same parent). The hand's order is that position, so the
// list shows the brothers by it and nothing else.

/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorItemsResponse['books'][number]} Book */
/** @typedef {Book['items'][number]} Item */
/** @typedef {{ item: Item, depth: number, childCount: number, open: boolean }} ListRowData */

const CLOSED_STATES = new Set(['done', 'cancelled'])
// The levels whose children are shown at first; a task folds its subtasks until it is pressed.
const OPEN_LEVELS = new Set(['goal', 'project'])

export const isClosed = (item) => CLOSED_STATES.has(item.state)

export const rowKey = (item) => `${item.book}:${item.id}`

const byPositionThenId = (a, b) => a.position - b.position || a.id - b.id

/** The rows grouped by their parent (`null` for the goals, and for a row whose parent is not among the rows), each group in the hand's order. */
export function childrenByParent(items) {
  const known = new Set(items.map((item) => item.id))
  const groups = new Map()
  for (const item of items) {
    const parent = item.parent_id !== null && known.has(item.parent_id) ? item.parent_id : null
    if (!groups.has(parent)) groups.set(parent, [])
    groups.get(parent).push(item)
  }
  for (const group of groups.values()) group.sort(byPositionThenId)
  return groups
}

/** The key of a fold in `pressed`: a row that stands in the trees of several tiers (`scope` is the tier's id) is folded in each tree alone. */
export const foldKey = (item, scope = '') => (scope ? `${scope}/${rowKey(item)}` : rowKey(item))

/** Whether the children of `item` are shown: what the operator pressed, else by the level. */
export const isOpen = (item, pressed, scope = '') => (pressed.has(foldKey(item, scope)) ? pressed.get(foldKey(item, scope)) : OPEN_LEVELS.has(item.level))

/**
 * The rows of one book, from the goals down, each followed by its children when it is open. Closed rows (done, cancelled) are left
 * out unless `showClosed`, and so are the rows under a row that is left out.
 * @param {Item[]} items
 * @param {{ showClosed: boolean, pressed: Map<string, boolean>, scope?: string }} view `scope` is the id of the tier whose tree it is, when it is one
 * @returns {ListRowData[]}
 */
export function visibleRows(items, { showClosed, pressed, scope = '' }) {
  const groups = childrenByParent(items)
  const shown = (item) => showClosed || !isClosed(item)
  const rows = []
  const walk = (parent, depth) => {
    for (const item of (groups.get(parent) || []).filter(shown)) {
      const childCount = (groups.get(item.id) || []).filter(shown).length
      const open = childCount > 0 && isOpen(item, pressed, scope)
      rows.push({ item, depth, childCount, open })
      if (open) walk(item.id, depth + 1)
    }
  }
  walk(null, 0)
  return rows
}

/** The ids of every child of `parentId` (hidden ones too, as the backend wants exactly the children), in the hand's order. */
export function siblingIds(items, parentId) {
  const known = new Set(items.map((item) => item.id))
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
