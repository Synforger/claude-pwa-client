// The rows of the gantt as one flat list, from the tree the list draws (goals, their projects, the tasks, the subtasks of each task folded
// into one line of their own, which stands one level inside its task as the subtasks do): each row with the levels above it (for the lines at the left), its bar and what the bar says of it. A goal's
// and a project's bar is a summary of what stands under it. The folds are the list's. When a project's tasks carry labels, its open rows are cut under its bar into one band for each label
// (a row of its own with a summary bar, the tasks of the label under it) and last the band of the tasks with none; a task under several labels stands whole under the first and as a
// folded line (no bar) under each of the others. No screen, no request.

import { coverOf, isUndated, placeBar, spanOf } from './ganttBar.js'
import { listTree } from './listTree.js'
import { questionsOf } from './listStats.js'
import { milestoneLines, milestoneRows } from './milestoneData.js'

const LATE_MARKS = ['overdue', 'due_passed']
const SUMMARY_LEVELS = new Set(['goal', 'project'])

/**
 * @typedef {object} GanttRow
 * @property {string} key `<book>:<id>`, and `<book>:<id>:subs` for the line that holds a task's subtasks
 * @property {'milestone' | 'goal' | 'project' | 'label' | 'task' | 'folded' | 'subs' | 'subtask'} kind `label` is the band of one label under a project (its `labelName` is null for the tasks with no label) and `folded` the line of a task under its other labels (`alsoIn` says how many others)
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
 * @property {string | null} [labelName] on a `label` band: the label, null for the band of the tasks with none
 * @property {number} [alsoIn] on a `folded` line: how many other places the task stands in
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

const labelsOf = (node) => [...new Set(node.item.labels || [])].sort()

/** The tasks of a project cut by label: a band for each label by name and last the band of the tasks with none (left out when empty); a task under several labels is `nodes` of the first and `folded` of the others. */
function labelBands(tasks) {
  const names = [...new Set(tasks.flatMap(labelsOf))].sort()
  const bands = [...names, null].map((label) => ({ label, nodes: [], folded: [] }))
  for (const node of tasks) {
    const own = labelsOf(node)
    const homes = own.length > 0 ? own : [null]
    homes.forEach((label, at) => {
      const band = bands.find((one) => one.label === label)
      if (at === 0) band.nodes.push(node)
      else band.folded.push({ node, alsoIn: homes.length - 1 })
    })
  }
  return bands.filter((band) => band.nodes.length + band.folded.length > 0)
}

/** The band of one label under a project: the label's own row, with a summary bar over the days of the tasks under it (the project's guides and one for the label). */
function labelRow(band, project, book, guides, range, options) {
  const span = coverOf(spansBelow({ children: band.nodes }, options), null)
  const item = { ...project.item, id: `${project.item.id}:label:${band.label ?? ''}`, level: 'label', title: band.label ?? '', permanent_key: null, marks: [], labels: [] }
  return {
    key: `${book}:${project.item.id}:label:${band.label ?? ''}`, kind: 'label', item, node: { item, parent: project.item.id, tier: null, isWay: false, open: true, proposalCount: 0, children: band.nodes },
    book, guides: [...guides, 'label'], isSummary: true, isLate: false, span, bar: span ? placeBar(span, range) : null, noDate: false, asked: null, milestones: [], projects: [], labelName: band.label,
  }
}

/** The line of a task under one of its other labels: its title and where else it stands, no bar. */
function foldedRow(entry, band, book, guides) {
  const { node, alsoIn } = entry
  return {
    key: `${book}:${node.item.id}:also:${band.label}`, kind: 'folded', item: node.item, node: { ...node, children: [], open: false }, book, guides: [...guides, 'label', 'task'], isSummary: false, isLate: false,
    span: null, bar: null, noDate: false, asked: null, milestones: [], projects: [], alsoIn,
  }
}

/** Draw a project's open tasks in bands by label. → false (nothing is drawn) when none of its tasks has a label, or the view asks for no bands. */
function walkBands(project, book, guides, range, options, milestonesOf, out) {
  const tasks = project.children.filter((node) => node.item.level === 'task')
  if (!options.labelSplit || !tasks.some((node) => labelsOf(node).length > 0)) return false
  walk(project.children.filter((node) => node.item.level !== 'task'), book, guides, range, options, milestonesOf, out)
  for (const band of labelBands(tasks)) {
    out.push(labelRow(band, project, book, guides, range, options))
    walk(band.nodes, book, [...guides, 'label'], range, options, milestonesOf, out)
    for (const entry of band.folded) out.push(foldedRow(entry, band, book, guides))
  }
  return true
}

function walk(nodes, book, above, range, options, milestonesOf, out) {
  for (const node of nodes) {
    const guides = [...above, node.item.level]
    out.push(rowOf(node, book, guides, range, options, milestonesOf))
    if (node.item.level === 'task' && node.children.length > 0) {
      out.push(subsRow(node, book, guides))
      if (node.open) walk(node.children, book, above.concat('task'), range, options, milestonesOf, out)
    } else if (node.open && !(node.item.level === 'project' && walkBands(node, book, guides, range, options, milestonesOf, out))) {
      walk(node.children, book, guides, range, options, milestonesOf, out)
    }
  }
}

/**
 * @param {import('./boardData.js').Book[]} books
 * @param {{ scope: import('./tierId.js').Tier | null, showDone: boolean, showCancelled: boolean, showProvisional?: boolean, pressed: Map<string, boolean>, labelSplit?: boolean }} view as the list takes them (`showDone` is its `showClosed`); `labelSplit` (on unless it is false) cuts a project's tasks into bands by label
 * @param {ReturnType<typeof import('./ganttRange.js').rangeOf>} range
 * @returns {GanttRow[]} the rows from the top, the books one after the other (the milestones of a book first, in the order of their days); a standing row (one with a `permanent_key`) holds no day and has
 *   no bar, and the rows under it are drawn as under any other; each carries its `group`
 */
export function ganttRows(books, view, range) {
  const rows = []
  for (const book of books) {
    const options = { showCancelled: view.showCancelled, labelSplit: view.labelSplit !== false }
    for (const entry of milestoneRows(book, view)) rows.push(milestoneRow(entry, book.name, range, options))
    walk(listTree(book.items, { ...view, showClosed: view.showDone, showCancelled: view.showCancelled === true }), book.name, [], range, options, milestoneLines(book).milestonesOf, rows)
  }
  let group = -1
  return rows.map((row, at) => {
    if (startsGroup(row, rows[at - 1])) group += 1
    return { ...row, group }
  })
}
