// The lines of the gantt as one flat list, from the tables the page draws (`table/useTablePage.js`: the rows, their order and their headings are the table's): the milestones first (a row each, with the PJs tied to it), then a heading line
// for each heading the face stacks (folded by its head, open or shut at first as the "open at first" choices say), a line for each row of the kind the face lists, with the lines of its requests under it (or, where the face makes the requests
// no rows, one folded line that counts them); a row that stands in two places has a line in each. Each carries the bar it is drawn with, the lines at its left (`guides`: the level of each heading above it, outermost first) and the box
// it stands in (a heading of the first step starts one). A theme's and a PJ's bar (a heading's too) sums up the days of the tasks under it, from the earliest start to the latest end; a milestone's, a task's and a request's is its own days.
// Every line is one row high, so the lines of dependence find a row by its place in the list. No screen, no request.

import { rowKey } from './boardData.js'
import { coverOf, isUndated, placeBar, spanOf } from './ganttBar.js'
import { questionsOf } from './listStats.js'

const LATE_MARKS = ['overdue', 'due_passed']
const SUMMARY_KINDS = new Set(['theme', 'project'])
/** The level a heading of a kind of row stands for (its colour and its tag); a heading of another kind (a holder, a state, a day, a label) has none of its own. */
const LEVEL_OF_GROUP = { theme: 'goal', milestone: 'milestone', project: 'project' }
/** The line at the left a heading of a kind stands for in the rows under it: its level's colour, the accent for a label, a plain one for the other kinds. */
const GUIDE_OF_GROUP = { theme: 'goal', milestone: 'milestone', project: 'project', label: 'label' }
/** The level whose "open at first" choice a heading is shut or open by. */
const OPEN_LEVEL_OF_GROUP = { theme: 'goal', project: 'project' }

/**
 * @typedef {object} GanttLine
 * @property {'row' | 'heading' | 'machine' | 'requests'} type `requests` is the folded line of the requests under a task when the face makes them no rows
 * @property {string} key the key of the line (`<book>:<id>` for a row, so a line of dependence finds it; the heading's id for a heading)
 * @property {string} id the name of the line among the lines of the chart: its key, with a count after it for the second line and the ones after it of a row that stands in several places
 * @property {number} section the table the line stands in (a machine's rows are a table of their own)
 * @property {number} box the box the line stands in: the milestones, a machine, and each heading of the first step are one each
 * @property {string[]} guides the levels of the headings above the line, outermost first (the line of the row's own level is its own)
 * @property {ReturnType<typeof spanOf>} span null when the line has no bar
 * @property {ReturnType<typeof placeBar> | null} bar
 * @property {object} [row] on a row: the row of the table (its item, kind, state)
 * @property {number} [places] on a row: how many places the row stands in (a mark is drawn for two or more)
 * @property {object} [item] on a row: the row's own item
 * @property {string} [level] on a row and a heading: the level its colour is told by (goal, milestone, project, task, subtask; a heading of another kind has `heading`)
 * @property {boolean} [request] on a row: it stands under its task
 * @property {boolean} [isSummary] on a row: the bar sums up the tasks under it (a theme, a PJ)
 * @property {boolean} [isLate] on a row: it is open and past its due day or deadline
 * @property {boolean} [noDate] on a row: no day at all, so no bar and a tag that says so
 * @property {object[]} [projects] on a milestone's row: the PJs tied to it
 * @property {object} [node] on a heading: the node of the table
 * @property {string} [guide] on a heading: the line at its left that the rows under it carry on (its level's colour, `label` or `plain`)
 * @property {number} [depth] on a heading: how many headings it stands inside
 * @property {boolean} [open] on a heading and on a `requests` line: what is under it is shown
 * @property {number} [count] on a `requests` line: how many requests the task has
 * @property {number} [asked] on a `requests` line: how many of them wait for the operator
 * @property {string | null} [machine] on a machine line: the machine's name
 */

const isLate = (item) => item.state !== 'done' && item.marks.some((mark) => LATE_MARKS.includes(mark))

/** The line of a row of the table. `trail` is the levels of the headings above it. */
function rowLine(row, request, trail, context, places = 1) {
  const { item, kind } = row
  const { options, range, section, table } = context
  const isSummary = SUMMARY_KINDS.has(kind)
  // A standing row is a holder with no day of its own: it stands in the table as any other, with no bar.
  const span = item.permanent_key ? null : isSummary ? coverOf(row.tasks.map((task) => spanOf(task, options)), item.deadline || null) : spanOf(item, options)
  return {
    type: 'row', key: rowKey(item), places, section, box: 0, guides: trail, row, item, level: item.level, request, isSummary, isLate: !isSummary && isLate(item), span, bar: span ? placeBar(span, range) : null,
    noDate: !isSummary && !item.permanent_key && isUndated(item, options),
    projects: kind === 'milestone' ? table.belowOf(item, 'project') : [],
  }
}

/** Put a line into `out` in the box now open. */
function place(line, out, context) {
  const name = `${line.section}:${line.type}:${line.key}`
  const seen = context.seen.get(name) ?? 0
  context.seen.set(name, seen + 1)
  line.id = seen === 0 ? line.key : `${line.key}~${seen + 1}`
  line.box = context.boxes.n
  context.boxes.fresh = false
  out.push(line)
}

/** Open the next box: the lines after it stand in it. */
function openBox(boxes) {
  boxes.n += 1
  boxes.fresh = true
}

const isOpenBy = (context, key, byLevel) => (context.pressed.has(key) ? context.pressed.get(key) : byLevel)

/** The lines of a task's requests: under its row when the face makes them rows, else one folded line that counts them (and holds them while it is open). */
function requestLines(node, trail, context, out, spans) {
  const under = [...trail, 'task']
  const rowsOf = (rows) => rows.map((request) => {
    const line = rowLine(request, true, under, context)
    spans.push(line.span)
    return line
  })
  if (node.requests.length > 0) {
    for (const line of rowsOf(node.requests)) place(line, out, context)
    return
  }
  if (node.held.length === 0 || context.showRequests) return
  const key = `${context.section}/req:${rowKey(node.row.item)}`
  const open = isOpenBy(context, key, context.openLevels.task === true)
  const asked = questionsOf(node.held.map((request) => ({ item: request.item }))).count
  place({ type: 'requests', key: `${rowKey(node.row.item)}:subs`, foldKey: key, section: context.section, box: 0, guides: under, row: node.row, item: node.row.item, level: 'subtask', count: node.held.length, asked, open, span: null, bar: null }, out, context)
  if (open) for (const line of rowsOf(node.held)) place(line, out, context)
}

/** Put the lines of `nodes` into `out`; → the spans of the rows under them (a shut heading's too), what a heading above sums up. */
function walk(nodes, trail, context, out) {
  const spans = []
  for (const node of nodes) {
    if (node.type === 'line') {
      const line = rowLine(node.row, false, trail, context, node.places)
      place(line, out, context)
      spans.push(line.span)
      requestLines(node, trail, context, out, spans)
    } else {
      const { group } = node
      const key = `${context.section}/${node.id}`
      const level = LEVEL_OF_GROUP[group] ?? 'heading'
      const heading = {
        type: 'heading', key: node.id, foldKey: key, section: context.section, box: 0, guides: trail, guide: GUIDE_OF_GROUP[group] ?? 'plain', node, level, depth: trail.length, span: null, bar: null,
        open: isOpenBy(context, key, OPEN_LEVEL_OF_GROUP[group] ? context.openLevels[OPEN_LEVEL_OF_GROUP[group]] === true : true),
      }
      if (trail.length === 0 && !context.boxes.fresh) openBox(context.boxes)
      const inner = []
      place(heading, out, context)
      const below = walk(node.nodes, [...trail, GUIDE_OF_GROUP[group] ?? 'plain'], context, inner)
      heading.span = coverOf(below, null)
      heading.bar = heading.span ? placeBar(heading.span, context.range) : null
      if (heading.open) out.push(...inner)
      spans.push(...below)
    }
  }
  return spans
}

/**
 * @param {{ machine: string | null, table: ReturnType<typeof import('./table/tableRows.js').buildTable>, milestoneTable?: ReturnType<typeof import('./table/tableRows.js').buildTable> | null }[]} sections the tables of the page, this machine's first;
 *   `milestoneTable` is the milestones of the page as rows (none where the face lists milestones itself)
 * @param {{ range: ReturnType<typeof import('./ganttRange.js').rangeOf>, pressed: Map<string, boolean>, openLevels: Record<string, boolean>, showCancelled: boolean, showRequests: boolean, named: boolean }} view
 *   `pressed` holds what the operator pressed open or shut, each as `<section>/<heading id>` (`<section>/req:<row>` for the requests of a task), and goes before `openLevels`, what is open at first
 * @returns {GanttLine[]} the lines from the top, the tables one after the other
 */
export function ganttLines(sections, { range, pressed, openLevels, showCancelled, showRequests, named }) {
  const out = []
  const boxes = { n: -1, fresh: true }
  const seen = new Map()
  sections.forEach(({ machine, table, milestoneTable }, section) => {
    const context = { options: { showCancelled }, range, section, pressed, openLevels, showRequests, boxes, seen, table }
    openBox(boxes)
    if (named) {
      place({ type: 'machine', key: `machine:${machine ?? ''}`, section, box: 0, guides: [], machine, span: null, bar: null }, out, context)
      openBox(boxes)
    }
    if (milestoneTable && milestoneTable.count > 0) {
      const milestones = { ...context, table: milestoneTable }
      walk(milestoneTable.nodes, [], milestones, out)
      openBox(boxes)
    }
    walk(table.nodes, [], context, out)
  })
  return out
}
