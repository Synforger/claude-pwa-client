// The lines of the gantt as one flat list, from the tables the page draws (`table/useTablePage.js`: the rows, their order and their headings are the table's): a heading line for each heading the face stacks
// (shut when it is folded), a line for each row of the kind the face lists with the lines of its requests under it, and a folded line for a row that stands in two places. Each carries the bar it is drawn with.
// A theme's and a PJ's bar (a heading's too) sums up the days of the tasks under it, from the earliest start to the latest end; a milestone's, a task's and a request's is its own days. Every line is one row high,
// so the lines of dependence find a row by its place in the list. No screen, no request.

import { rowKey } from './boardData.js'
import { coverOf, isUndated, placeBar, spanOf } from './ganttBar.js'

const LATE_MARKS = ['overdue', 'due_passed']
const SUMMARY_KINDS = new Set(['theme', 'project'])

/**
 * @typedef {object} GanttLine
 * @property {'row' | 'heading' | 'folded' | 'machine'} type
 * @property {string} key the key of the line (`<book>:<id>` for a row, so a line of dependence finds it; the heading's id for a heading)
 * @property {number} section the table the line stands in (a machine's rows are a table of their own)
 * @property {ReturnType<typeof spanOf>} span null when the line has no bar
 * @property {ReturnType<typeof placeBar> | null} bar
 * @property {object} [row] on a row: the row of the table (its item, kind, state)
 * @property {object} [item] on a row: the row's own item
 * @property {string} [level] on a row: the item's level (goal, milestone, project, task, subtask), what the colour of its bar is told by
 * @property {boolean} [request] on a row: it stands under its task
 * @property {boolean} [isSummary] on a row: the bar sums up the tasks under it (a theme, a PJ)
 * @property {boolean} [isLate] on a row: it is open and past its due day or deadline
 * @property {boolean} [noDate] on a row: no day at all, so no bar and a tag that says so
 * @property {object} [node] on a heading or a folded line: the node of the table
 * @property {number} [depth] on a heading: how many headings it stands inside
 * @property {boolean} [open] on a heading: its lines are shown
 * @property {string | null} [machine] on a machine line: the machine's name
 */

const isLate = (item) => item.state !== 'done' && item.marks.some((mark) => LATE_MARKS.includes(mark))

/** The line of a row of the table. */
function rowLine(row, request, context) {
  const { item, kind } = row
  const { options, range, section } = context
  const isSummary = SUMMARY_KINDS.has(kind)
  // A standing row is a holder with no day of its own: it stands in the table as any other, with no bar.
  const span = item.permanent_key ? null : isSummary ? coverOf(row.tasks.map((task) => spanOf(task, options)), item.deadline || null) : spanOf(item, options)
  return {
    type: 'row', key: rowKey(item), section, row, item, level: item.level, request, isSummary, isLate: !isSummary && isLate(item), span, bar: span ? placeBar(span, range) : null,
    noDate: !isSummary && !item.permanent_key && isUndated(item, options),
  }
}

/** Put the lines of `nodes` into `out`; → the spans of the rows under them (a shut heading's too), what a heading above sums up. */
function walk(nodes, depth, context, out) {
  const spans = []
  for (const node of nodes) {
    if (node.type === 'line') {
      const line = rowLine(node.row, false, context)
      out.push(line)
      spans.push(line.span)
      for (const request of node.requests) {
        const under = rowLine(request, true, context)
        out.push(under)
        spans.push(under.span)
      }
    } else if (node.type === 'folded') {
      out.push({ type: 'folded', key: node.id, section: context.section, node, span: null, bar: null })
    } else {
      const heading = { type: 'heading', key: node.id, section: context.section, node, depth, open: !context.shut.has(`${context.section}/${node.id}`), span: null, bar: null }
      const inner = []
      const below = walk(node.nodes, depth + 1, context, inner)
      heading.span = coverOf(below, null)
      heading.bar = heading.span ? placeBar(heading.span, context.range) : null
      out.push(heading)
      if (heading.open) out.push(...inner)
      spans.push(...below)
    }
  }
  return spans
}

/**
 * @param {{ machine: string | null, table: ReturnType<typeof import('./table/tableRows.js').buildTable> }[]} sections the tables of the page, this machine's first
 * @param {{ range: ReturnType<typeof import('./ganttRange.js').rangeOf>, shut: Set<string>, showCancelled: boolean, named: boolean }} view `shut` holds the headings that are folded, each as `<section>/<heading id>`; `named` says a machine's name stands over its rows
 * @returns {GanttLine[]} the lines from the top, the tables one after the other
 */
export function ganttLines(sections, { range, shut, showCancelled, named }) {
  const out = []
  sections.forEach(({ machine, table }, section) => {
    if (named) out.push({ type: 'machine', key: `machine:${machine ?? ''}`, section, machine, span: null, bar: null })
    walk(table.nodes, 0, { options: { showCancelled }, range, section, shut }, out)
  })
  return out
}
