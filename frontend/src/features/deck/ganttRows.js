// The rows of the gantt as one flat list, from the tree the list draws (goals, their projects, the tasks, the subtasks of each task folded
// into one line of their own, which stands one level inside its task as the subtasks do): each row with the levels above it (for the lines at the left), its bar and what the bar says of it. A goal's
// and a project's bar is a summary of what stands under it. The folds are the list's. No screen, no request.

import { coverOf, isUndated, placeBar, spanOf } from './ganttBar.js'
import { listTree } from './listTree.js'
import { questionsOf } from './listStats.js'
import { milestoneLines, milestoneRows } from './milestoneData.js'

const LATE_MARKS = ['overdue', 'due_passed']
const SUMMARY_LEVELS = new Set(['goal', 'project'])

/**
 * @typedef {object} GanttRow
 * @property {string} key `<book>:<id>`, and `<book>:<id>:subs` for the line that holds a task's subtasks
 * @property {'milestone' | 'goal' | 'project' | 'task' | 'subs' | 'subtask'} kind
 * @property {import('./boardData.js').Item} item the row's own row (the task, for the line of its subtasks)
 * @property {import('./listTree.js').ListNode} node
 * @property {string} book
 * @property {string[]} guides the levels from the goal down to this row's own, one line at the left for each (the line of subtasks has the subtask's too)
 * @property {boolean} isSummary the bar sums up the rows below (a goal, a project)
 * @property {boolean} isLate the row is open and past its due day or deadline
 * @property {ReturnType<typeof spanOf>} span null when the row has no bar
 * @property {boolean} noDate a task or a subtask that has no day at all: no bar, and a tag that says so
 * @property {ReturnType<typeof placeBar> | null} bar
 * @property {{ count: number, first: string | null }} asked on the line of subtasks: how many wait for the operator
 * @property {import('./boardData.js').Item[]} milestones for a project: the milestones it works toward (the row's tag "→ <milestone>"); empty for any other row
 * @property {import('./boardData.js').Item[]} projects for a milestone: the projects tied to it; empty for any other row
 * @property {number} group the box the row stands in, from 0: the milestones of the screen are one, and every row at the top of the tree (a goal, a project with no goal) starts the next with the rows under it
 */

/** The span of every task and subtask under `node` (shown or folded), the rows left out by the view excepted; a project under a goal gives its rows, not its own days. */
function spansBelow(node, options) {
  return node.children.flatMap((child) => {
    const own = SUMMARY_LEVELS.has(child.item.level) || child.item.permanent_key ? [] : [spanOf(child.item, options)]
    return [...own, ...spansBelow(child, options)]
  })
}

const isLate = (item) => item.state !== 'done' && item.marks.some((mark) => LATE_MARKS.includes(mark))

function rowOf(node, book, guides, range, options, milestonesOf) {
  const { item } = node
  const isSummary = SUMMARY_LEVELS.has(item.level)
  // A standing row is a holder with no day of its own: it stands in the tree as the list draws it, with no bar.
  const span = item.permanent_key ? null : isSummary ? coverOf(spansBelow(node, options), item.deadline || null) : spanOf(item, options)
  return {
    key: `${book}:${item.id}`, kind: item.level, item, node, book, guides, isSummary, isLate: !isSummary && isLate(item),
    span, bar: span ? placeBar(span, range) : null, noDate: !isSummary && !item.permanent_key && isUndated(item, options), asked: null,
    milestones: item.level === 'project' ? milestonesOf.get(item.id) || [] : [], projects: [],
  }
}

function subsRow(node, book, guides) {
  return { key: `${book}:${node.item.id}:subs`, kind: 'subs', item: node.item, node, book, guides: [...guides, 'subtask'], isSummary: false, isLate: false, span: null, bar: null, noDate: false, asked: questionsOf(node.children), milestones: [], projects: [] }
}

/** The row of a milestone: a diamond on its day (it has no start), with the projects tied to it; it stands over the book's goals and holds no fold. */
function milestoneRow({ item, projects, isWay }, book, range, options) {
  const span = spanOf(item, options)
  const node = { item, parent: 'root', tier: null, isWay, open: false, proposalCount: 0, children: [] }
  return {
    key: `${book}:${item.id}`, kind: 'milestone', item, node, book, guides: [], isSummary: false, isLate: isLate(item), span, bar: span ? placeBar(span, range) : null,
    noDate: isUndated(item, options), asked: null, milestones: [], projects,
  }
}

/** Whether `row` opens a new box: a milestone after a row that is none, or a row at the top of the tree (its own level the only line at its left). */
const startsGroup = (row, previous) => {
  if (!previous) return true
  if (row.kind === 'milestone') return previous.kind !== 'milestone'
  return row.guides.length === 1
}

function walk(nodes, book, above, range, options, milestonesOf, out) {
  for (const node of nodes) {
    const guides = [...above, node.item.level]
    out.push(rowOf(node, book, guides, range, options, milestonesOf))
    if (node.item.level === 'task' && node.children.length > 0) {
      out.push(subsRow(node, book, guides))
      if (node.open) walk(node.children, book, above.concat('task'), range, options, milestonesOf, out)
    } else if (node.open) {
      walk(node.children, book, guides, range, options, milestonesOf, out)
    }
  }
}

/**
 * @param {import('./boardData.js').Book[]} books
 * @param {{ scope: import('./tierId.js').Tier | null, showDone: boolean, showCancelled: boolean, showProvisional?: boolean, pressed: Map<string, boolean> }} view as the list takes them (`showDone` is its `showClosed`)
 * @param {ReturnType<typeof import('./ganttRange.js').rangeOf>} range
 * @returns {GanttRow[]} the rows from the top, the books one after the other (the milestones of a book first, in the order of their days); a standing row (one with a `permanent_key`) holds no day and has
 *   no bar, and the rows under it are drawn as under any other; each carries its `group`
 */
export function ganttRows(books, view, range) {
  const rows = []
  for (const book of books) {
    const options = { showCancelled: view.showCancelled }
    for (const entry of milestoneRows(book, view)) rows.push(milestoneRow(entry, book.name, range, options))
    walk(listTree(book.items, { ...view, showClosed: view.showDone, showCancelled: view.showCancelled === true }), book.name, [], range, options, milestoneLines(book).milestonesOf, rows)
  }
  let group = -1
  return rows.map((row, at) => {
    if (startsGroup(row, rows[at - 1])) group += 1
    return { ...row, group }
  })
}
