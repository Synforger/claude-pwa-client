// The rows a page is made of, read from the rows of its book: what is under a goal (its projects), under a project (its tasks, each followed by its requests), and tied to a milestone (its projects),
// and every row below them for the progress and the timeline. No screen, no request. Used by `PageRows.jsx`, `pageProgress.js`, `pageTimeline.js`, `pageQuestions.js` and the pages.

import { isClosed } from '../boardData.js'
import { milestoneLines } from '../milestoneData.js'

const byPosition = (a, b) => a.position - b.position || a.id - b.id

/** The rows whose parent is `id`, in the hand's order. */
export const childrenOf = (items, id) => items.filter((row) => row.parent_id === id).sort(byPosition)

/** Every row below `id` (its children, theirs, and so on). */
export function descendantsOf(items, id) {
  const found = []
  const pending = [id]
  const seen = new Set(pending)
  while (pending.length > 0) {
    for (const child of childrenOf(items, pending.shift())) {
      if (seen.has(child.id)) continue
      seen.add(child.id)
      found.push(child)
      pending.push(child.id)
    }
  }
  return found
}

/** The project a row is under (the row itself for a project), null for a row that has none among `items`. */
export function projectOf(item, items) {
  const byId = new Map(items.map((row) => [row.id, row]))
  for (let row = item, guard = 0; row && guard < items.length + 1; row = byId.get(row.parent_id), guard += 1) if (row.level === 'project') return row
  return null
}

/** The projects tied to a milestone, in the hand's order. */
export const projectsOfMilestone = (book, milestone) => milestoneLines(book).projectsOf.get(milestone.id) ?? []

/** The milestones a project works toward that are still ahead of it, in the order of their days. */
export const milestonesOfProject = (book, project) => milestoneLines(book).milestonesOf.get(project.id) ?? []

/** The milestones of the projects of a goal, each once, in the order of their days. */
export function milestonesOfGoal(book, goal) {
  const { milestonesOf } = milestoneLines(book)
  const found = new Map()
  for (const project of childrenOf(book.items, goal.id)) for (const milestone of milestonesOf.get(project.id) ?? []) found.set(milestone.id, milestone)
  return [...found.values()].sort((a, b) => (a.due || '9999-12-31').localeCompare(b.due || '9999-12-31') || a.id - b.id)
}

/**
 * The rows a page holds below its head: the projects of a goal, the tasks of a project each followed by its requests (the subtasks under it), the projects tied to a milestone.
 * @param {import('./pageState.js').Page} page
 * @param {import('../boardData.js').Book} book
 * @returns {{ item: object, depth: number }[]}
 */
export function pageRowsOf(page, book) {
  const row = book.items.find((item) => item.id === page.id)
  if (!row) return []
  if (page.kind === 'goal') return childrenOf(book.items, row.id).map((item) => ({ item, depth: 0 }))
  if (page.kind === 'milestone') return projectsOfMilestone(book, row).map((item) => ({ item, depth: 0 }))
  return childrenOf(book.items, row.id).flatMap((task) => [{ item: task, depth: 0 }, ...childrenOf(book.items, task.id).map((item) => ({ item, depth: 1 }))])
}

/**
 * The rows a page shows of `rows`: with `showClosed` off the done and cancelled rows are left out, the requests under an open task too (and counted in `hidden`); with it on they stand under the open ones, in the order of the day they were
 * done, each task keeping its requests under it. `closedAt` is where the first of them stands (null when none is shown).
 * @param {{ item: object, depth: number }[]} rows
 * @returns {{ rows: { item: object, depth: number }[], hidden: { done: number, cancelled: number }, closedAt: number | null }}
 */
export function shownRows(rows, { showClosed }) {
  const hidden = { done: 0, cancelled: 0 }
  const units = []
  for (const row of rows) {
    if (row.depth === 0 || units.length === 0) units.push([row])
    else units[units.length - 1].push(row)
  }
  const open = units.filter(([head]) => !isClosed(head.item))
  const closed = units.filter(([head]) => isClosed(head.item))
  if (!showClosed) {
    for (const [head] of closed) hidden[head.item.state] += 1
    // A closed request under a task that is still open is left out too, and counted.
    const kept = open.flatMap((unit) => unit.filter(({ item }, at) => {
      if (at === 0 || !isClosed(item)) return true
      hidden[item.state] += 1
      return false
    }))
    return { rows: kept, hidden, closedAt: null }
  }
  closed.sort(([a], [b]) => (b.item.done_at ?? '').localeCompare(a.item.done_at ?? ''))
  const openRows = open.flat()
  return { rows: [...openRows, ...closed.flat()], hidden, closedAt: closed.length > 0 ? openRows.length : null }
}
