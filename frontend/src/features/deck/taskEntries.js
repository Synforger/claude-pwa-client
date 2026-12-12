// The tasks of every book as the kanban and the gantt both read them: in the order the list draws them (goals, their projects, the
// tasks of each project, each in the hand's order), each with the project it stands in and its subtasks, cut to the tier the screen
// is narrowed to. A standing row (one with a `permanent_key`, such as "waiting for a decision") is never closed and holds no day, so it is
// no task of these screens, as it is none of the day's. No screen, no request.

import { childrenByParent } from './boardData.js'
import { isInScope, tierResolver } from './tierId.js'

/**
 * @typedef {object} TaskEntry
 * @property {import('./boardData.js').Item} item the task
 * @property {import('./boardData.js').Item | null} project the nearest project above it, null for a task that stands in none
 * @property {import('./boardData.js').Item[]} subtasks every subtask of it, in the hand's order
 * @property {import('./tierId.js').Tier | null} tier the tier that holds it (its own, else that of the row above)
 * @property {string} book the name of the book it is in
 */

/**
 * @param {import('./boardData.js').Book[]} books
 * @param {import('./tierId.js').Tier | null} scope the tier the screen is narrowed to (the tasks that tier holds and the tiers below it), null for all
 * @returns {TaskEntry[]}
 */
export function taskEntries(books, scope) {
  const entries = []
  for (const book of books) {
    const groups = childrenByParent(book.items)
    const tierOf = tierResolver(book.items)
    const walk = (parentId, project) => {
      for (const item of groups.get(parentId) || []) {
        if (item.level !== 'task') {
          walk(item.id, item.level === 'project' ? item : project)
          continue
        }
        if (item.permanent_key) continue
        const tier = tierOf(item)
        if (scope && !isInScope(tier, scope)) continue
        entries.push({ item, project, subtasks: groups.get(item.id) || [], tier, book: book.name })
      }
    }
    walk(null, null)
  }
  return entries
}
