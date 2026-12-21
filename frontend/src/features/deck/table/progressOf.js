// How far a goal or a project has come, as the table says it: the rows under it by their state, the share of the estimate and of the actual, and the state Deck derives from them. Deck sends these
// on the row (`progress`, `derived_state`); a row that does not carry them is worked out here from its children, so that the table reads one way for both. No screen, no request.

import { isClosed } from '../boardData.js'

const COUNTED_LEVEL = { goal: 'project', project: 'task', task: 'subtask' }
const DERIVED_LEVELS = new Set(['goal', 'project'])
const SUM_DIGITS = 10

const sum = (...values) => values.reduce((total, value) => total + (value ?? 0), 0)
const roundOf = (value) => (value === null ? null : Number(value.toFixed(SUM_DIGITS)))

/** The % of the 7-day window written on a row: its own and that of its children, null when none is written. */
const pctOf = (head, children) => (head == null && children == null ? null : roundOf(sum(head, children)))

/**
 * The progress of a goal (its projects), a project (its tasks) or a task (its requests); null for a request. A request is counted by the same rule. A row that Deck gave `progress` keeps it. A cancelled row is out of the count.
 * @param {import('../boardData.js').Item} item
 * @param {Map<number | null, import('../boardData.js').Item[]>} groups the rows by their parent (`childrenByParent`)
 * @returns {{ done: number, total: number, doing: number, waiting: number, todo: number, estimate_pct: number | null, actual_pct: number | null } | null}
 */
export function progressOf(item, groups) {
  if (item.progress && typeof item.progress === 'object') return item.progress
  const level = COUNTED_LEVEL[item.level]
  if (!level) return null
  const counted = (groups.get(item.id) || []).filter((row) => row.level === level && row.state !== 'cancelled')
  const count = (state) => counted.filter((row) => row.state === state).length
  return {
    done: count('done'),
    total: counted.length,
    doing: count('doing'),
    waiting: count('waiting'),
    todo: counted.filter((row) => row.state === 'todo' || row.state === 'someday' || row.state === 'provisional').length,
    estimate_pct: pctOf(item.estimate_head_pct, item.estimate_children_pct),
    actual_pct: pctOf(item.actual_head_pct, item.actual_children_pct),
  }
}

/**
 * The state a goal or a project shows: `derived_state` when Deck gave it, else from the rows under it (all not started → `todo`, any moving or done → `doing`, no row open and at least one done →
 * `done_ready`). A row that is done or cancelled keeps its own state, and so does any other level.
 * @returns {string} a state of a row, or `done_ready`
 */
export function shownStateOf(item, groups) {
  if (isClosed(item) || !DERIVED_LEVELS.has(item.level)) return item.state
  if (item.derived_state) return item.derived_state
  const progress = progressOf(item, groups)
  if (!progress) return item.state
  if (progress.total > 0 && progress.done === progress.total) return 'done_ready'
  if (progress.doing + progress.waiting + progress.done > 0) return 'doing'
  return 'todo'
}
