// The rows of the flat list: the tasks and the requests of every book that the view shows, each one line with the way down to it (goal › PJ, and the task for a request), taken
// out of the tree the list draws (listTree.js), so the tier it is narrowed to, the done and provisional rows and the milestones are cut as the tree cuts them. A goal, a project
// and a milestone are not rows here: they are the way, and the headings. The folds do not matter: every row under a goal is a line. No screen, no request.

import { milestoneLines } from './milestoneData.js'
import { itemRecord } from './sortData.js'

const LEAF_LEVELS = new Set(['task', 'subtask'])

/** The key of a book among the books of every machine. */
export const bookKeyOf = (book) => `${book.machine || ''}:${book.name}`

/**
 * @param {{ book: import('./boardData.js').Book, nodes: import('./listTree.js').ListNode[] }[]} sections the books with their trees, this machine's and the other machines'
 * @returns {{ node: import('./listTree.js').ListNode, way: string[], bookKey: string, record: ReturnType<typeof itemRecord> }[]} a line for each task and request the tree shows
 */
export function flatRows(sections) {
  const rows = []
  for (const { book, nodes } of sections) {
    const { milestonesOf } = milestoneLines(book)
    const bookKey = bookKeyOf(book)
    const walk = (list, way, project) => {
      for (const node of list) {
        const { item } = node
        const toward = item.level === 'project' ? item : project
        if (LEAF_LEVELS.has(item.level) && !node.isWay) {
          const leaf = { ...node, children: [], open: false }
          rows.push({ node: leaf, way, bookKey, record: itemRecord(item, { ref: undefined, tier: node.tier, milestones: toward ? milestonesOf.get(toward.id) || [] : [] }) })
        }
        walk(node.children, [...way, item.title], toward)
      }
    }
    walk(nodes, [], null)
  }
  // the record stands for its line when the screen sorts, and points back at it
  return rows.map((row) => ({ ...row, record: { ...row.record, ref: row } }))
}
