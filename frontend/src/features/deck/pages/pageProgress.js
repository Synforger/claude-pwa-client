// How far a goal or a project has come, read from the rows under it: how many of the rows below are done of how many there are (a cancelled one is not counted), how many are moving, waiting or not begun,
// and the estimate and the actual of its own as a share of the 7-day window. The backend gives the same as `progress` and `derived_state` of the row (Deck derives them, nobody writes them): a row that
// carries them is read as they say, and the figures here stand in until every row does. No screen, no request. Used by `PageProgress.jsx` and `PageHead.jsx`.

import { childrenOf } from './pageTree.js'

const sum = (head, children) => (head == null && children == null ? null : (head ?? 0) + (children ?? 0))

/** @typedef {{ done: number, total: number, doing: number, waiting: number, todo: number, estimate_pct: number | null, actual_pct: number | null }} Progress */
/** @typedef {'todo' | 'doing' | 'done_ready'} DerivedState */

/** The progress of `item` counted from its children among `items`. */
export function countedProgress(item, items) {
  const below = childrenOf(items, item.id).filter((row) => row.state !== 'cancelled')
  const count = (...states) => below.filter((row) => states.includes(row.state)).length
  return {
    done: count('done'),
    total: below.length,
    doing: count('doing'),
    waiting: count('waiting'),
    todo: count('todo', 'someday', 'provisional'),
    estimate_pct: sum(item.estimate_head_pct, item.estimate_children_pct),
    actual_pct: sum(item.actual_head_pct, item.actual_children_pct),
  }
}

/** The progress of the row as the backend gave it, else counted here. */
export const progressOf = (item, items) => item.progress ?? countedProgress(item, items)

/** The state Deck derives from below: none of the rows below begun is `todo`, any moving or done while another is open is `doing`, nothing open and something done is `done_ready` (the owner closes it). */
export function derivedStateOf(item, items) {
  if (item.derived_state) return item.derived_state
  const { done, total, doing, waiting } = progressOf(item, items)
  if (total > 0 && done === total) return 'done_ready'
  return doing + waiting + done > 0 ? 'doing' : 'todo'
}

/** The share of the bar that is filled, 0 to 100. */
export const barShare = (part, whole) => (whole > 0 ? Math.min(100, Math.round((part / whole) * 100)) : 0)
