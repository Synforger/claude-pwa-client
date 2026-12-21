// The rows a page is made of, read from the rows of its book: what is under a row (its children and every row below them, for the progress and the timeline), the project a row is under, and what is tied to a
// milestone. The rows a page lists are the view's (`table/RowsView.jsx`). No screen, no request. Used by `pageState.js`, `pageFeed.js` and the pages.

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
