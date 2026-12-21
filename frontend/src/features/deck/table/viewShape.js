// The shape of how a page shows its rows: the kind (table, kanban, gantt), the filters, and for the table the kind of row it lists (the row kind), the headings stacked, the order stacked, the columns it shows,
// how done rows show, whether requests, provisional and cancelled rows show, whether a PJ's tasks are cut by label, which kinds of row a gantt opens at first and whether the kanban draws requests as cards.
// Two forms: the choices the face keeps on the device (`DEFAULT_TABLE_VIEW`, read by the views) and the view a preset keeps (`GET`/`PUT /deck/operator/view-presets`, snake_case). Each value is taken only
// when it has the right shape. No screen, no request.

import { DEFAULT_OPEN_LEVELS } from '../boardData.js'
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
export const FACT_COLUMNS = ['assignee', 'due', 'state', 'progress', 'estimate', 'marks']
export const COLUMNS = [...KIND_COLUMNS, ...FACT_COLUMNS]
/** The columns shown when the choice is not made: the facts a row of any kind has an answer for. */
export const DEFAULT_FACT_COLUMNS = ['assignee', 'due', 'state', 'progress', 'marks']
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

/** The filters of the saved view and the choices of the split they come from: the saved view calls the books step `book`. */
const FILTER_OF_SPLIT = { agent: 'agent', machine: 'machine', kind: 'book', tier: 'tier' }
const ALL_WORD = 'all'
/** The words a heading was kept under in a value saved before the kinds of row, read as the headings of today. */
const OLDER_GROUP = { goal: THEME, project: PROJECT, tier: 'assignee', state: 'state' }

export const DEFAULT_TABLE_VIEW = Object.freeze({
  rowKind: TASK,
  closedMode: 'hide',
  showCancelled: false,
  showProvisional: false,
  showRequests: true,
  labelSplit: true,
  columns: null,
  tableSort: Object.freeze([Object.freeze({ column: 'state', direction: ASC }), Object.freeze({ column: 'due', direction: ASC })]),
  tableGroup: Object.freeze([]),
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

/** The columns the choice names (null is "the ones the row kind and the headings leave"). */
export function readColumns(value) {
  return Array.isArray(value) ? COLUMNS.filter((column) => value.includes(column)) : null
}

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
    columns: readColumns(given.columns),
    tableSort: readSort(given.tableSort),
    tableGroup: readGroups(given.tableGroup),
  }
}

/** The columns the choice wants: the choice itself, or the ones a table starts with (before the row kind and the headings take theirs away). */
export const wantedColumns = (columns) => columns ?? [...KIND_COLUMNS, ...DEFAULT_FACT_COLUMNS]

/** Whether the headings say what a column says, so the column goes while they are there. */
export const isSaidByHeadings = (column, groups) => REDUNDANT_GROUPS.has(column) && groups.includes(column)

/**
 * The columns the table draws, in their order: the choice (or the ones a row kind and its headings leave), without the column of the row kind itself (its rows are the title column) and the ones the headings say.
 * @param {{ columns: string[] | null, rowKind: string, groups: string[] }} view
 */
export function shownColumns({ columns, rowKind, groups }) {
  const wanted = wantedColumns(columns)
  return COLUMNS.filter((column) => wanted.includes(column) && column !== rowKind && !isSaidByHeadings(column, groups))
}

/** The filters of a saved view out of the split: a step that lets everything through is left out, the others name the one value chosen. */
export const filtersOf = (split) => Object.fromEntries(Object.entries(FILTER_OF_SPLIT).filter(([step]) => split[step] && split[step] !== ALL_WORD).map(([step, name]) => [name, [split[step]]]))

/** The split a saved view's filters make: a filter that is not there lets everything through. */
export const splitOf = (filters) => Object.fromEntries(Object.entries(FILTER_OF_SPLIT).map(([step, name]) => [step, Array.isArray(filters?.[name]) && typeof filters[name][0] === 'string' ? filters[name][0] : ALL_WORD]))

/** The view a preset keeps, out of the kind the seat shows, the split (the four filters) and the choices of the face. `columns` is null while the columns follow the row kind and the headings. */
export function presetViewOf({ kind, split, display }) {
  return {
    kind,
    filters: filtersOf(split),
    row_kind: display.rowKind,
    group: [...display.tableGroup],
    sort: display.tableSort.map((part) => ({ ...part })),
    columns: display.columns ? [...display.columns] : null,
    closed_mode: display.closedMode,
    show_requests: display.showRequests,
    show_provisional: display.showProvisional,
    show_cancelled: display.showCancelled,
    label_split: display.labelSplit,
    open_levels: { ...display.openLevels },
    requests_as_cards: display.showSubtasks,
  }
}

/**
 * What a preset's view puts back: the kind of the seat, the split and the choices of the face (with the kinds opened at first and the requests as cards); null when it is not a view.
 * @returns {{ kind: string, split: object, display: ReturnType<typeof readTableView> & { openLevels: Record<string, boolean>, showSubtasks: boolean } } | null}
 */
export function appliedOfPreset(view) {
  if (!view || typeof view !== 'object' || !KINDS.includes(view.kind)) return null
  const levels = view.open_levels && typeof view.open_levels === 'object' ? view.open_levels : {}
  return {
    kind: view.kind,
    split: splitOf(view.filters),
    display: {
      ...readTableView({
        rowKind: view.row_kind, closedMode: view.closed_mode, showCancelled: view.show_cancelled, showProvisional: view.show_provisional, showRequests: view.show_requests,
        labelSplit: view.label_split, columns: view.columns, tableSort: view.sort, tableGroup: view.group,
      }),
      openLevels: Object.fromEntries(Object.entries(DEFAULT_OPEN_LEVELS).map(([level, open]) => [level, typeof levels[level] === 'boolean' ? levels[level] : open])),
      showSubtasks: view.requests_as_cards === true,
    },
  }
}
