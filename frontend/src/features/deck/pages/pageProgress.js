// How far a goal or a project has come, as the backend works it out from the rows under it and sends on the row (`progress`: how many of the rows just under are done of how many there are, a cancelled one
// left out, how many are moving, waiting or not begun, and the estimate and the actual as a share of the 7-day window; `derived_state`: `todo`, `doing` or `done_ready`, which only the owner closes).
// Nothing is counted on the screen for a goal and a project: a row that has none of these (a task, a backend that does not send them) has none. A milestone's head says how many of the PJs tied to it are done (counted from
// those rows, as the table does) and how many of the tasks tied to it, which the backend counts (`progress.tasks`) and which is left out until it does. No screen, no request. Used by `PageProgress.jsx` and `PageHead.jsx`.

/** @typedef {{ done: number, total: number, doing: number, waiting: number, review: number, todo: number, estimate_pct: number | null, actual_pct: number | null }} Progress */
/** @typedef {'todo' | 'doing' | 'done_ready'} DerivedState */

/** The progress of the row as the backend gave it, null for a row that has none. @returns {Progress | null} */
export const progressOf = (item) => item.progress ?? null

/** The state Deck derives from below, null for a row that has none. @returns {DerivedState | null} */
export const derivedStateOf = (item) => item.derived_state ?? null

/** The share of the bar that is filled, 0 to 100. */
export const barShare = (part, whole) => (whole > 0 ? Math.min(100, Math.round((part / whole) * 100)) : 0)

/** The tasks of a milestone that are done of all tied to it, as the backend counts them (`progress.tasks`); null while it does not send them. @returns {{ done: number, total: number } | null} */
export function taskCountsOf(item) {
  const tasks = item.progress?.tasks
  return tasks && Number.isFinite(tasks.done) && Number.isFinite(tasks.total) ? { done: tasks.done, total: tasks.total } : null
}

/** The PJs of a milestone that are done of all tied to it (a cancelled one is outside), as the table's row of the milestone counts them. @param {object[]} projects the PJs tied to the milestone */
export function projectCountsOf(projects) {
  const counted = projects.filter((project) => project.state !== 'cancelled')
  return { done: counted.filter((project) => project.state === 'done').length, total: counted.length }
}
