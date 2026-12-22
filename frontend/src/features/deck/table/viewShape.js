// The shape of how a page shows its rows: the kind (table, kanban, gantt), the filters, and for the table the kind of row it lists (the row kind), the headings stacked, the order stacked, the columns it shows,
// how done rows show, whether requests, provisional and cancelled rows show, whether a PJ's tasks are cut by label, which kinds of row a gantt opens at first and whether the kanban draws requests as cards.
// The choices the face keeps on the device (`DEFAULT_TABLE_VIEW`, read by the views); the form a preset keeps them in is presetShape.js. Each value is taken only when it has the right shape. No screen, no request.

import { readColumnList } from './columnOrder.js'
import { DONE_ORDERS, INSIDE_ORDERS, LABEL_ORDERS, MACHINE_ORDERS } from './orderChoices.js'
import { DEFAULT_PLACE_ORDER, PLACE_ORDERS } from './placeOrder.js'
import { MILESTONE, PROJECT, ROW_KINDS, TASK, THEME, isAbove } from './rowRelations.js'

export const TABLE = 'table'
export const KANBAN = 'kanban'
export const GANTT = 'gantt'

/** The kinds a page shows its rows as, in the order of the bar. */
export const KINDS = [TABLE, KANBAN, GANTT]

/** The page of every book the split lets through, from the top: `{ book, rootId }` names one book (null for every book) and the row the rows stand under (null for the whole book). */
export const EVERY_BOOK = Object.freeze({ book: null, rootId: null })

export { ROW_KINDS }
/** The columns that hold the rows above or below a row, the kinds in the order of their height. */
export const KIND_COLUMNS = ROW_KINDS
/** The columns of a row's own facts. */
export const FACT_COLUMNS = ['assignee', 'due', 'deadline', 'state', 'progress', 'estimate', 'marks']
export const COLUMNS = [...KIND_COLUMNS, ...FACT_COLUMNS]
/** The columns shown when the choice is not made: the facts a row of any kind has an answer for. */
export const DEFAULT_FACT_COLUMNS = ['assignee', 'due', 'deadline', 'state', 'progress', 'marks']
/** What the rows can be headed by: a kind above the row's (or its own kind, for a theme in a theme and a milestone in a milestone), the holder, the state, the band of the due day, the label. A task is never a heading. */
export const GROUP_KINDS = [THEME, MILESTONE, PROJECT, 'assignee', 'state', 'due', 'label']
/** The headings whose column says the same thing, so the column goes while the heading is there. */
const REDUNDANT_GROUPS = new Set([THEME, MILESTONE, PROJECT, 'assignee', 'state'])
/** What an order can be made of: the hand's order, the title, the columns that stand above the row, and the facts (the marks are words, not an order). */
export const SORT_COLUMNS = ['hand', 'name', THEME, MILESTONE, PROJECT, ...FACT_COLUMNS.filter((column) => column !== 'marks')]
export const HAND = 'hand'
export const CLOSED_MODES = ['hide', 'bottom', 'flow']
export const ASC = 'asc'
export const DESC = 'desc'
/** The choices of an order that was fixed before: what stands first inside a heading, how the boxes of a cell stand (see placeOrder.js), how the headings of labels stand, how the done column of the kanban runs, which machine's rows stand first. */
export { DONE_ORDERS, INSIDE_ORDERS, LABEL_ORDERS, MACHINE_ORDERS, PLACE_ORDERS }

/** The words a heading was kept under in a value saved before the kinds of row, read as the headings of today. */
const OLDER_GROUP = { goal: THEME, project: PROJECT, tier: 'assignee', state: 'state' }

export const DEFAULT_TABLE_VIEW = Object.freeze({
  rowKind: TASK,
  closedMode: 'hide',
  showCancelled: false,
  showProvisional: false,
  showRequests: true,
  labelSplit: true,
  // whether a table of PJs lists the tasks that belong to no PJ after them
  showLoose: true,
  insideOrder: INSIDE_ORDERS[0],
  placeOrder: DEFAULT_PLACE_ORDER,
  labelOrder: LABEL_ORDERS[0],
  doneOrder: DONE_ORDERS[0],
  machineOrder: MACHINE_ORDERS[0],
  columns: null,
  tableSort: Object.freeze([Object.freeze({ column: 'state', direction: ASC }), Object.freeze({ column: 'due', direction: ASC })]),
  tableGroup: Object.freeze([]),
  // Whether the operator (or a preset) chose the headings: until then the gantt opens as the tree of themes and PJs (`viewForKind`), the table with none.
  groupChosen: false,
})

const isOneOf = (options, value) => options.includes(value)
const asBoolean = (value, fallback) => (typeof value === 'boolean' ? value : fallback)

/** Whether rows of `rowKind` can be headed by `group`. */
export function groupFits(group, rowKind) {
  if (!GROUP_KINDS.includes(group)) return false
  if (![THEME, MILESTONE, PROJECT].includes(group)) return true
  return isAbove(group, rowKind) || (group === rowKind && group !== PROJECT)
}

/** The headings held to what the table offers: one it does not know is dropped, so is one twice, and a single heading kept under a saved word is read as the heading of today. */
export function readGroups(value) {
  const list = Array.isArray(value) ? value : typeof value === 'string' && OLDER_GROUP[value] ? [OLDER_GROUP[value]] : []
  return [...new Set(list.filter((group) => GROUP_KINDS.includes(group)))]
}

/** The order held to what the table offers: a column it does not have or one twice is dropped. Any number stack. */
export function readSort(value) {
  if (!Array.isArray(value)) return DEFAULT_TABLE_VIEW.tableSort
  const seen = new Set()
  const kept = []
  for (const part of value) {
    if (!part || !isOneOf(SORT_COLUMNS, part.column) || seen.has(part.column)) continue
    seen.add(part.column)
    kept.push({ column: part.column, direction: part.direction === DESC ? DESC : ASC })
  }
  return kept
}

/** The order of the boxes of the cells of the theme and the milestone columns, each taken only when it is one of the orders. */
export function readPlaceOrder(value) {
  const given = value && typeof value === 'object' ? value : {}
  return Object.freeze(Object.fromEntries(Object.entries(DEFAULT_PLACE_ORDER).map(([kind, first]) => [kind, isOneOf(PLACE_ORDERS, given[kind]) ? given[kind] : first])))
}

/** The columns the choice names, each once, in the order the choice names them (null is "the ones the row kind and the headings leave"). */
export const readColumns = (value) => readColumnList(value, COLUMNS)

/** The choices of the table out of what the device remembers (a value kept in the form that held done and cancelled rows together as `showClosed` is read too). */
export function readTableView(saved) {
  const given = saved && typeof saved === 'object' ? saved : {}
  const keptOpen = given.showClosed === true
  return {
    rowKind: isOneOf(ROW_KINDS, given.rowKind) ? given.rowKind : DEFAULT_TABLE_VIEW.rowKind,
    closedMode: isOneOf(CLOSED_MODES, given.closedMode) ? given.closedMode : keptOpen ? 'flow' : DEFAULT_TABLE_VIEW.closedMode,
    showCancelled: asBoolean(given.showCancelled, keptOpen),
    showProvisional: asBoolean(given.showProvisional, DEFAULT_TABLE_VIEW.showProvisional),
    showRequests: asBoolean(given.showRequests, DEFAULT_TABLE_VIEW.showRequests),
    labelSplit: asBoolean(given.labelSplit, DEFAULT_TABLE_VIEW.labelSplit),
    showLoose: asBoolean(given.showLoose, DEFAULT_TABLE_VIEW.showLoose),
    insideOrder: isOneOf(INSIDE_ORDERS, given.insideOrder) ? given.insideOrder : DEFAULT_TABLE_VIEW.insideOrder,
    placeOrder: readPlaceOrder(given.placeOrder),
    labelOrder: isOneOf(LABEL_ORDERS, given.labelOrder) ? given.labelOrder : DEFAULT_TABLE_VIEW.labelOrder,
    doneOrder: isOneOf(DONE_ORDERS, given.doneOrder) ? given.doneOrder : DEFAULT_TABLE_VIEW.doneOrder,
    machineOrder: isOneOf(MACHINE_ORDERS, given.machineOrder) ? given.machineOrder : DEFAULT_TABLE_VIEW.machineOrder,
    columns: readColumns(given.columns),
    tableSort: readSort(given.tableSort),
    tableGroup: readGroups(given.tableGroup),
    groupChosen: asBoolean(given.groupChosen, DEFAULT_TABLE_VIEW.groupChosen),
  }
}

/** The headings the gantt opens with, before any are chosen: the tree of themes and their PJs, each folded by its head. */
export const GANTT_FIRST_GROUPS = Object.freeze([THEME, PROJECT])

/**
 * The choices of the face as the view of `kind` reads them: the gantt that has no headings chosen yet starts as the tree (the choices stay the table's: the parts, and what they keep, are the same).
 * @template {{ tableGroup: string[], groupChosen?: boolean }} T
 * @param {T} display
 * @param {string} kind
 * @returns {T}
 */
export const viewForKind = (display, kind) => (kind === GANTT && !display.groupChosen ? { ...display, tableGroup: GANTT_FIRST_GROUPS } : display)

/** The columns the choice wants, in the order of the choice: the choice itself, or the ones a table starts with (before the row kind and the headings take theirs away). */
export const wantedColumns = (columns) => columns ?? [...KIND_COLUMNS, ...DEFAULT_FACT_COLUMNS]

/** Whether the headings say what a column says, so the column goes while they are there. */
export const isSaidByHeadings = (column, groups) => REDUNDANT_GROUPS.has(column) && groups.includes(column)

/** The columns of the kinds above the rows that a page says for every row it lists: the rows of a PJ's page are tasks of that one PJ, so the PJ, and the themes and milestones it stands in, are the same on each (the page of a theme or a milestone lists rows that stand in other places too). */
const SAID_BY_PAGE = { [PROJECT]: [THEME, MILESTONE, PROJECT] }

/** Whether the page the table stands in (`pageKind`, the kind of its row; null for the seat) says what a column says, so the column is not drawn. */
export const isSaidByPage = (column, pageKind) => (SAID_BY_PAGE[pageKind] ?? []).includes(column)

/**
 * The columns the table draws, in the order of the choice (or of `COLUMNS` while the choice is not made): the choice (or the ones a row kind and its headings leave), without the column of the row kind itself (its rows are the title column), the ones the headings say and the ones the page says.
 * @param {{ columns: string[] | null, rowKind: string, groups: string[], pageKind?: string | null }} view `pageKind` is the kind of the row the page stands in (null for the seat)
 */
export function shownColumns({ columns, rowKind, groups, pageKind = null }) {
  return wantedColumns(columns).filter((column) => COLUMNS.includes(column) && column !== rowKind && !isSaidByHeadings(column, groups) && !isSaidByPage(column, pageKind))
}
